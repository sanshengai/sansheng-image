"""Assemble full-slide PNGs or editable slides with optional embedded fonts."""
from __future__ import annotations

import argparse
import io
import json
import math
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stylebook import pptx_fonts as fonts
from stylebook.overlay import local_asset

SLIDE_W, SLIDE_H = 12192000, 6858000
EMU_PER_PT = 12700
TABLE_FONT_PT = 17
TABLE_LINE_PT = 22.0
TABLE_ROW_PAD_PT = 10.0
SAFE_BOTTOM = 0.94
FONT = "PingFang SC"


def _strings(value):
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list) or any(not isinstance(x, str) or not x.strip() for x in value):
        raise ValueError("正文与要点须为文字或文字列表")
    return list(value)


def _rows(table):
    if table is None:
        return []
    if isinstance(table, dict):
        if set(table) - {"headers", "rows", "columns"} or ("columns" in table and "headers" in table):
            raise ValueError("表格只支持 headers/columns 与 rows")
        head = table.get("headers", table.get("columns"))
        table = ([head] if head else []) + table["rows"]
    if (not isinstance(table, list) or not table
            or any(not isinstance(r, list) or not r or len(r) != len(table[0]) for r in table)
            or any(not isinstance(v, (str, float, int)) for r in table for v in r)):
        raise ValueError("原生表格须为等宽行，单元格限文字与数字")
    return [[str(v) for v in row] for row in table]


def _estimate_table_height_pt(rows: list[list[str]], width_emu: int) -> float:
    """Estimate rendered table height in points to catch slides that overflow the safe bottom."""
    cols = len(rows[0])
    col_w_pt = max(40.0, (width_emu / EMU_PER_PT) / cols - 20.0)
    total_pt = 0.0
    for row in rows:
        max_lines = 1
        for cell in row:
            cell_lines = 0
            for seg in cell.split("\n"):
                seg_w = sum(TABLE_FONT_PT if ord(ch) > 127 else TABLE_FONT_PT * 0.56 for ch in seg)
                cell_lines += max(1, math.ceil(seg_w / col_w_pt))
            max_lines = max(max_lines, cell_lines)
        total_pt += max_lines * TABLE_LINE_PT + TABLE_ROW_PAD_PT
    return total_pt


def content(item):
    entries = (item.get("text") or {}).get("items", [])
    primary = item.get("rendered_text", entries)
    if not isinstance(primary, list) or ("rendered_text" in item and not primary):
        raise ValueError("rendered_text 须为非空列表")
    title = item.get("title")
    body = []
    points = []
    for entry in primary:
        if not isinstance(entry, dict) or not isinstance(entry.get("text"), str) or not entry["text"].strip():
            raise ValueError("文字条目为空")
        value = entry["text"]
        if entry.get("role") == "title":
            if title and title != value:
                raise ValueError("标题冲突")
            title = value
        elif entry.get("role") in ("bullet", "point"):
            points.append(value)
        else:
            body.append(value)
    if "rendered_text" in item and any(x["text"] not in [e["text"] for e in primary] for x in entries):
        raise ValueError("rendered_text 与 text.items 不一致，请合并为完整文字")
    if not title:
        title = item.get("what", "")
    for key in ("subtitle", "body"):
        if key in item:
            body.extend(_strings(item[key]))
    raw_points = item.get("slide_points") if item.get("slide_points") else item.get("points")
    if raw_points:
        points.extend(_strings(raw_points))
    seen_text = {t.strip() for t in body}
    dedup_points = []
    for pt in points:
        norm = pt.strip()
        if norm not in seen_text:
            seen_text.add(norm)
            dedup_points.append(pt)
    points = dedup_points
    columns = item.get("columns", [])
    if columns and (not isinstance(columns, list) or len(columns) != 2 or not all(columns)):
        raise ValueError("分栏需要两列")
    columns = [_strings(c) for c in columns]
    rows = _rows(item.get("table"))
    if not isinstance(title, str) or not (title.strip() or body or points or columns or rows):
        raise ValueError("幻灯片没有文字")
    return title, body, points, columns, rows


def slide_text(item):
    title, body, points, *_ = content(item)
    return title, body + points


def _image_title(slide, face, title, x, y, width, height):
    from PIL import Image, ImageDraw
    face = face.font_variant(size=280)
    draw = ImageDraw.Draw(Image.new("L", (1, 1)))
    l, t, r, b = draw.multiline_textbbox((0, 0), title, font=face, spacing=30)
    bitmap = Image.new("RGBA", (r-l+12, b-t+12))
    ImageDraw.Draw(bitmap).multiline_text((6-l, 6-t), title, font=face, fill="#153E38", spacing=30)
    buf = io.BytesIO()
    bitmap.save(buf, "PNG")
    buf.seek(0)
    scale = min(width / bitmap.width, height / bitmap.height, SLIDE_H * .09 / 280)
    pic = slide.shapes.add_picture(buf, x, y + int(.02 * SLIDE_H),
                                   int(bitmap.width * scale), int(bitmap.height * scale))
    pic._element.nvPicPr.cNvPr.set("descr", title)


def build(plan: dict, images: Path, out: Path, mode: str = "illustration", *,
          base_path=None, require_receipt: bool = False) -> Path:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Pt
    if mode not in ("illustration", "full") or not plan.get("items"):
        raise ValueError("组装模式不正确或缺少页面")
    prs = Presentation()
    prs.slide_width, prs.slide_height = SLIDE_W, SLIDE_H
    seen, faces, cache = set(), {}, {}

    def register(file, text, default):
        if file is None:
            return default
        if file not in cache:
            family, slot, data = fonts.read_face(base_path, file, text, require_receipt=require_receipt)
            old = faces.setdefault(family, {}).setdefault(slot, data)
            if old != data:
                raise ValueError("同名字体的同一字重存在不同文件")
            cache[file] = (family, slot)
        else:
            # Recheck glyphs on *every* page even when sharing an embedded part.
            family, slot, data = fonts.read_face(base_path, file, text, require_receipt=require_receipt)
            if data != faces[family][slot]:
                raise ValueError("页面间字体文件改变")
        return cache[file]

    for it in plan["items"]:
        key = it["id"]
        if isinstance(key, int) and not isinstance(key, bool):
            key = str(key)
        if (not isinstance(key, str) or not key.strip() or key in (".", "..")
                or re.search(r"[/\\:\x00]", key) or key.casefold() in seen):
            raise ValueError("页面 id 非法或重名")
        seen.add(key.casefold())
        s = prs.slides.add_slide(prs.slide_layouts[6])
        wide = it.get("layout") == "wide"
        if mode == "full" or it.get("background") != "plain":
            s.shapes.add_picture(str(local_asset(images, key + ".png")), 0, 0, SLIDE_W, SLIDE_H)
        else:
            s.background.fill.solid()
            s.background.fill.fore_color.rgb = RGBColor.from_string("FFF9EF")
        notes = s.notes_slide.notes_text_frame
        notes.text = it.get("notes", it.get("why", ""))
        if mode == "full":
            fonts.style(notes, (FONT, "regular"), 12)
            continue
        title, body, points, columns, rows = content(it)
        opts = {**plan, **it}
        image = opts.get("title_mode", "editable") == "image"
        if opts.get("title_mode", "editable") not in ("image", "editable"):
            raise ValueError("未知标题模式")
        title_file, body_file = opts.get("title_font_file"), opts.get("body_font_file")
        for kind in ("title_font_file", "body_font_file"):
            if kind in opts and (not isinstance(opts[kind], str) or not opts[kind].strip()):
                raise ValueError("字体路径为空")
            if kind in opts:
                local_asset(base_path, opts[kind])
        if image and (not title_file or not title.strip()):
            raise ValueError("图片标题必须指定标题与标题字体")
        lines = body + ["• " + p for p in points]
        actual = "\n".join(lines + [v for row in columns + rows for v in row])
        body_font = register(body_file, actual, (FONT, "regular")) if actual.strip() else (FONT, "regular")
        rich = wide or image or title_file or body_file or rows or columns
        ink = "153E38" if rich else None
        x, w = int(SLIDE_W * .05), int(SLIDE_W * (.90 if wide else .35))

        def box(txt, left, top, width, height, face, size, color, space=0):
            frame = s.shapes.add_textbox(left, int(top * SLIDE_H), width, int(height * SLIDE_H)).text_frame
            frame.word_wrap = True
            frame.text = txt
            fonts.style(frame, face, size, color, space)

        if image:
            face = fonts.read_face(base_path, title_file, title, editable=False,
                                   require_receipt=require_receipt)
            _image_title(s, face, title, x, int(.12 * SLIDE_H), w, int(.18 * SLIDE_H))
            notes.text = "\n".join(filter(None, [title, notes.text]))
        elif title:
            head = register(title_file, title, (FONT, "bold"))
            box(title, x, .12, w, .18, head, 36, ink)
        fonts.style(notes, (FONT, "regular"), 12)
        groups = int(bool(lines)) + int(bool(columns)) + int(bool(rows))
        h = .55 / max(1, groups)
        top = .34
        if lines:
            box("\n".join(lines), x, top, w, h, body_font, 20, ink, 10)
            top += h
        if columns:
            for i, col in enumerate(columns):
                box("\n".join(col), x + int(i * w * .52), top, int(w * .48), h, body_font, 20,
                    "A54824" if not i else "15574C", 16)
            top += h
        if rows:
            avail_pt = (SAFE_BOTTOM - top) * (SLIDE_H / EMU_PER_PT)
            est_pt = _estimate_table_height_pt(rows, w)
            if est_pt > avail_pt:
                raise ValueError(
                    f"第 {key} 页表格共 {len(rows)} 行（估算高 {est_pt:.0f} pt > 可用 {avail_pt:.0f} pt），"
                    "超出页面安全底边，请拆页或精简行数"
                )
            table = s.shapes.add_table(len(rows), len(rows[0]), x, int(top * SLIDE_H),
                                       w, int(h * SLIDE_H)).table
            for i, row in enumerate(rows):
                for j, value in enumerate(row):
                    cell = table.cell(i, j)
                    cell.text = value
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = RGBColor.from_string(
                        "18554C" if i == 0 else ("F3EAD7" if i % 2 else "E4EFE9"))
                    cell.margin_left = Pt(14)
                    fonts.style(cell.text_frame, body_font, TABLE_FONT_PT, "FFFFFF" if not i else "153E38")
    fonts.embed(prs, faces)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("images")
    parser.add_argument("out")
    parser.add_argument("mode", nargs="?", default="illustration")
    parser.add_argument("--require-receipt", action="store_true")
    args = parser.parse_args()
    plan_path = Path(args.plan).resolve()
    print(build(json.loads(plan_path.read_text(encoding="utf-8")), Path(args.images), Path(args.out), args.mode,
                base_path=plan_path.parent, require_receipt=args.require_receipt))
