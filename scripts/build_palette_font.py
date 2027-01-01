"""Reproduce or verify the postcard title subset. Requires fonttools[woff], only for maintenance."""
from __future__ import annotations

import argparse
import base64
import re
import hashlib
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "gallery/fonts"
STYLESHEET = ROOT / "gallery/motion.css"  # 现有投影随 index.html 分发的唯一样式表
PAYLOAD = re.compile(r'(?<=data:font/woff2;base64,)[A-Za-z0-9+/=]+')
SOURCE_SHA = "6d2546bb189c732a8ca29af9e22457b152387d158aa459e4ac2ce1e51788b7fb"
LICENSE_SHA = "d7bdb1cee215b689e23c2f95672a6084c790542170648267a55114103d756a08"


def lettering() -> set[str]:
    rows = json.loads((ROOT / "palettes/palettes.json").read_text(encoding="utf-8"))["palettes"]
    labels = [p for p in rows if p["id"] not in {"brand", "orig"}]
    if len(labels) != 32 or len({p["group"] for p in labels}) != 7 or any(not p["name"] or not p["group"] for p in labels):
        raise ValueError("需要完整的 32 个色系名与 7 个组名")
    return set("".join(p["name"] + p["group"] for p in labels)) | {"宋"}  # 微印另用青、朱，已在色名里


def check_glyphs(font, chars: set[str], *, exact: bool = False) -> None:
    cmap = font.getBestCmap() or {}
    if not chars or not cmap:
        raise ValueError("字表或字体为空")
    missing = []
    for ch in sorted(chars):
        glyph = cmap.get(ord(ch))
        if not glyph or not font.getGlyphID(glyph) or not font["glyf"][glyph].numberOfContours:
            missing.append(ch)
    if missing:
        raise ValueError("缺少字形或轮廓为空：" + "".join(missing))
    if exact and (set(cmap) != set(map(ord, chars)) or font.flavor != "woff2"):
        raise ValueError("子集多字或格式错误")


def generate(source: Path | None = None) -> None:
    from fontTools import subset
    from fontTools.ttLib import TTFont

    license_raw = (FONTS / "OFL.txt").read_bytes()
    if hashlib.sha256(license_raw).hexdigest() != LICENSE_SHA:
        raise ValueError("OFL 许可文本与上游不一致")
    chars = lettering()
    css = STYLESHEET.read_text(encoding="utf-8")
    matches = PAYLOAD.findall(css)
    if len(matches) != 1:
        raise ValueError("样式表须恰好内联一份题签字体")
    if source:
        raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
            raise ValueError("只接受经核验的 Google Fonts Ma Shan Zheng 原版")
        face = TTFont(io.BytesIO(raw), recalcTimestamp=False)
        check_glyphs(face, chars)
        opts = subset.Options()
        opts.hinting = False
        opts.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]
        cutter = subset.Subsetter(options=opts)
        cutter.populate(text="".join(sorted(chars)))
        cutter.subset(face)
        names = face["name"]
        for idx, value in {0: license_raw.decode().splitlines()[0], 1: "Palette Brush", 2: "Regular",
                           3: "PaletteBrush-Regular-1", 4: "Palette Brush Regular", 6: "PaletteBrush-Regular",
                           13: license_raw.decode(), 14: "https://openfontlicense.org/"}.items():
            names.removeNames(nameID=idx)
            names.setName(value, idx, 3, 1, 0x409)
        face.flavor = "woff2"
        payload = io.BytesIO()
        face.save(payload)
        data = payload.getvalue()
    else:
        data = base64.b64decode(matches[0], validate=True)
    checked = TTFont(io.BytesIO(data))
    check_glyphs(checked, chars, exact=True)
    if checked["name"].getDebugName(13) != license_raw.decode():
        raise ValueError("子集未携带完整 OFL 许可")
    if source:
        STYLESHEET.write_text(PAYLOAD.sub(base64.b64encode(data).decode("ascii"), css), encoding="utf-8")
    print(f"32 套 / 7 组 / 含微印 {len(chars)} 字，零缺字，{len(data)} 字节")
    print(hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="传入 MaShanZheng-Regular.ttf 重建。缺省只验收已入库的子集。")
    generate(parser.parse_args().source)
