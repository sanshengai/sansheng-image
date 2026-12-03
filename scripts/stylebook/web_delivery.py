#!/usr/bin/env python3
"""将静态图母版（如 PNG）导出为网页/App 轻量交付版（WebP），或做交付体积与格式红线校验。

用法：
  python3 scripts/stylebook/web_delivery.py master.png -o delivery.webp --profile web-image
  python3 scripts/stylebook/web_delivery.py --check-only delivery.webp --profile web-cover
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from PIL import Image


@dataclass(frozen=True)
class WebImageProfile:
    name: str
    max_bytes: int
    default_quality: int
    min_quality: int
    allowed_exts: tuple[str, ...] = (".webp", ".avif", ".jpg", ".jpeg", ".svg")


PROFILES: dict[str, WebImageProfile] = {
    "web-image": WebImageProfile(name="web-image", max_bytes=600 * 1024, default_quality=82, min_quality=65),
    "web-cover": WebImageProfile(name="web-cover", max_bytes=350 * 1024, default_quality=82, min_quality=65),
    "web-thumb": WebImageProfile(name="web-thumb", max_bytes=120 * 1024, default_quality=80, min_quality=60),
}


def check_web_image(path: Path, profile_name: str = "web-image") -> tuple[list[str], dict[str, Any]]:
    """校验待上线网页/App 图片是否满足格式与体积预算。返回 (违规列表, 实测指标)。"""
    if profile_name not in PROFILES:
        raise ValueError(f"Unknown web image profile: {profile_name}")
    prof = PROFILES[profile_name]
    if not path.is_file() or path.stat().st_size == 0:
        return [f"Image missing or empty: {path}"], {}

    size_bytes = path.stat().st_size
    ext = path.suffix.lower()
    errors: list[str] = []
    width = None
    height = None
    mode = None

    if ext not in prof.allowed_exts:
        errors.append(
            f"Format {ext} is not recommended for web delivery (allowed: {', '.join(prof.allowed_exts)}); "
            "archive PNG masters locally and export WebP/AVIF for web/app delivery"
        )
    if size_bytes > prof.max_bytes:
        errors.append(
            f"Image size {size_bytes // 1024} KB exceeds {prof.name} budget {prof.max_bytes // 1024} KB"
        )
    if ext != ".svg":
        try:
            with Image.open(path) as img:
                img.verify()
            with Image.open(path) as img:
                width, height = img.size
                mode = img.mode
        except Exception as exc:  # noqa: BLE001
            errors.append(f"Corrupt or unreadable image: {exc}")

    metrics = {
        "path": str(path),
        "profile": prof.name,
        "ext": ext,
        "bytes": size_bytes,
        "width": width,
        "height": height,
        "mode": mode,
    }
    return errors, metrics


def export_web_image(
    src: Path,
    dst: Path,
    *,
    profile_name: str = "web-image",
    quality: int | None = None,
    max_edge: int | None = None,
) -> dict[str, Any]:
    """将母版图导出为 WebP 交付版，保留透明通道并在必要时平滑降阶质量以命中体积预算。"""
    if profile_name not in PROFILES:
        raise ValueError(f"Unknown web image profile: {profile_name}")
    if not src.is_file() or src.stat().st_size == 0:
        raise ValueError(f"Source image missing or empty: {src}")
    if dst.suffix.lower() != ".webp":
        raise ValueError(f"Output path must end with .webp: {dst}")

    prof = PROFILES[profile_name]
    start_q = prof.default_quality if quality is None else int(quality)
    src_bytes = src.stat().st_size
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".part.webp")

    try:
        with Image.open(src) as raw:
            img = raw.convert("RGBA") if "A" in raw.getbands() else raw.convert("RGB")
            if max_edge and max(img.size) > max_edge:
                img.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
            used_q = start_q
            for q in range(start_q, prof.min_quality - 1, -4):
                img.save(tmp, format="WEBP", quality=q, method=6)
                used_q = q
                if tmp.stat().st_size <= prof.max_bytes:
                    break
        errs, metrics = check_web_image(tmp, profile_name=profile_name)
        if errs:
            raise RuntimeError("Exported web image failed budget check: " + "; ".join(errs))
        tmp.replace(dst)
        return {
            "profile": profile_name,
            "quality": used_q,
            "src_bytes": src_bytes,
            "dst_bytes": metrics["bytes"],
            "savings_pct": round((1.0 - metrics["bytes"] / max(src_bytes, 1)) * 100.0, 1),
            "metrics": metrics,
        }
    finally:
        tmp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--profile", default="web-image", choices=sorted(PROFILES))
    parser.add_argument("--quality", type=int)
    parser.add_argument("--max-edge", type=int)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args(argv)

    if args.check_only:
        errs, metrics = check_web_image(args.input, profile_name=args.profile)
        print(json.dumps({"ok": not errs, "errors": errs, "metrics": metrics}, ensure_ascii=False, indent=2))
        return 0 if not errs else 1

    if not args.output:
        parser.error("Non-check mode requires -o / --output")
    report = export_web_image(
        args.input,
        args.output,
        profile_name=args.profile,
        quality=args.quality,
        max_edge=args.max_edge,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
