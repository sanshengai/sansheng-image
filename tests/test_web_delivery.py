"""网页/App 图片轻量交付导出与红线校验单测（含正反例、RGBA 透明通道与空输入）。"""
from __future__ import annotations

import random
import sys
from pathlib import Path

from PIL import Image
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from stylebook import web_delivery as wd  # noqa: E402


def _make_noisy_png(path: Path, size: tuple[int, int] = (900, 600), rgba: bool = False) -> Path:
    rng = random.Random(42)
    mode = "RGBA" if rgba else "RGB"
    img = Image.new(mode, size)
    px = img.load()
    for y in range(size[1]):
        for x in range(0, size[0], 3):
            r = (x * 7 + y * 3 + rng.randint(0, 25)) % 256
            g = (x * 5 + y * 11 + rng.randint(0, 25)) % 256
            b = (x * 13 + y * 2 + rng.randint(0, 25)) % 256
            val = (r, g, b, 0 if x < 120 else 255) if rgba else (r, g, b)
            for dx in range(min(3, size[0] - x)):
                px[x + dx, y] = val
    img.save(path, format="PNG")
    return path


def test_export_web_image_converts_png_master_to_budgeted_webp_and_preserves_alpha(tmp_path: Path):
    master = _make_noisy_png(tmp_path / "cover-master.png", size=(1000, 600), rgba=True)
    # 原始 PNG 必须被 web-cover 拦截
    bad_errs, _ = wd.check_web_image(master, profile_name="web-cover")
    assert any(".png" in e for e in bad_errs)

    out = tmp_path / "cover.webp"
    report = wd.export_web_image(master, out, profile_name="web-cover")
    assert out.is_file()
    assert report["dst_bytes"] < report["src_bytes"]
    ok_errs, metrics = wd.check_web_image(out, profile_name="web-cover")
    assert ok_errs == []
    assert metrics["mode"] == "RGBA"
    assert metrics["width"] == 1000 and metrics["height"] == 600


def test_check_web_image_rejects_oversized_corrupt_empty_and_missing(tmp_path: Path):
    empty = tmp_path / "empty.webp"
    empty.write_bytes(b"")
    corrupt = tmp_path / "corrupt.webp"
    corrupt.write_bytes(b"not-a-real-webp-image")
    oversized = tmp_path / "huge.webp"
    oversized.write_bytes(b"\x00" * (700 * 1024))

    for bad in (empty, tmp_path / "missing.webp", corrupt, oversized):
        errs, _ = wd.check_web_image(bad, profile_name="web-image")
        assert errs

    with pytest.raises(ValueError):
        wd.export_web_image(empty, tmp_path / "out.webp")
    with pytest.raises(ValueError):
        wd.export_web_image(corrupt, tmp_path / "out.png")
    with pytest.raises(ValueError):
        wd.check_web_image(empty, profile_name="unknown")
