"""Typeset local education cards using the exact-text font and wrapping helpers."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .overlay import _font, _face_for_text, _wrap_line

INK, MUTED, GREEN, PAPER, ORANGE = "#172F36", "#465B61", "#006B5D", "#FCFAF4", "#B53B22"
SIZE = (1080, 1440)


def field(row, name):
    value = row.get(name) if isinstance(row, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"缺少 {name}")
    return value.strip()


def paragraph(draw, value, box, size, color=INK, weight="regular"):
    left, top, right, bottom = box
    face = _face_for_text(weight, "sans", value)
    font = ImageFont.truetype(face[0], size, index=face[1]) if face else _font(weight, size)
    lines = [line for part in value.split("\n") for line in _wrap_line(draw, part, font, right-left)]
    for line in lines:
        bounds = draw.textbbox((left, top), line, font=font, anchor="lt")
        if bounds[2] > right+2 or bounds[3] > bottom:
            raise ValueError(f"文字放不下，请拆页或精简：{value[:12]}")
        draw.text((left, top), line, fill=color, font=font, anchor="lt")
        top += round(size*1.37)


def rectangle(box, size):
    if not isinstance(box, list) or len(box) != 4 or any(type(n) is not int for n in box):
        raise ValueError("矩形用四个整数表示")
    x, y, r, b = box
    if not (0 <= x < r <= size[0] and 0 <= y < b <= size[1]):
        raise ValueError("截图或标注越界")
    return box


def screen(image, draw, src, page, root):
    path = (root / field(src, "file")).resolve()
    if not path.is_relative_to(root):
        raise ValueError("截图路径越界")
    with Image.open(path) as raw:
        shot = ImageOps.exif_transpose(raw).convert("RGB")
    if src.get("size") != list(shot.size):
        raise ValueError("原始记录尺寸与截图不符，检查是否拉伸或换图")
    if "crop" in page:
        shot = shot.crop(rectangle(page["crop"], shot.size))
    w, h = shot.size
    box = rectangle(page.get("focus"), shot.size)
    shot = ImageOps.contain(shot, (920, 670), method=Image.Resampling.LANCZOS)
    if abs(shot.width*h-shot.height*w) > max(w, h):
        raise ValueError("显示比例不符")
    x, y = (1080-shot.width)//2, 480+(670-shot.height)//2
    image.paste(shot, (x, y))
    coords = [round(x+v*shot.width/w if i%2 == 0 else y+v*shot.height/h) for i,v in enumerate(box)]
    draw.rounded_rectangle(coords, radius=8, outline=ORANGE, width=6)
    label = "局部" if "crop" in page else "原屏"
    paragraph(draw, label+" · "+field(src, "caption"), (80,1164,1000,1217), 40, MUTED)
    return {"source_size":[w,h], "display_size":list(shot.size), "focus":coords,
            "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}


def render(page, sources, root, index, total):
    layout = page.get("layout", "plain") if isinstance(page, dict) else None
    labels = {"plain":"", "exam":"真题资料", "screen":"操作演示", "before_after":"改前改后",
              "diagram":"知识图解", "review":"复习清单"}
    if not isinstance(layout, str) or layout not in labels:
        raise ValueError("未知图卡版式")
    src = sources.get(field(page, "source"))
    field(src, "ref")
    fact = field(src, "fact")
    field(page, "purpose")
    heading, copy = field(page, "heading"), field(page, "copy")
    if layout in ("screen", "exam") and src.get("type") != layout:
        raise ValueError("请提供对应的真题或真屏依据")
    out = Image.new("RGB", SIZE, PAPER)
    draw = ImageDraw.Draw(out)
    draw.rectangle((80,76,137,89), fill=GREEN)
    paragraph(draw, labels[layout], (164,60,760,120), 38, GREEN, "bold")
    paragraph(draw, f"{index:02d} / {total:02d}", (795,60,1010,120), 36, MUTED)
    paragraph(draw, heading, (80,166,1000,396), 88 if index == 1 else 76, INK, "bold")
    draw.line((80,422,1000,422), fill="#B5C8C4", width=3)
    evidence = {}
    if layout == "screen":
        paragraph(draw, copy, (80,1230,1000,1390), 43)
        # Keep the caption and instructions outside the captured interface.
        evidence = screen(out, draw, src, page, root)
    elif layout == "exam":
        region, year, name = [field(src, k) for k in ("region","year","name")]
        if any(s not in fact for s in (region,year,name)) or len(year) != 4 or not year.isdigit():
            raise ValueError("地区、年份和题名须逐项核对")
        paragraph(draw, region+" · "+year, (80,500,1000,590), 52, GREEN, "bold")
        paragraph(draw, name, (80,654,1000,890), 74, INK, "bold")
        paragraph(draw, copy, (80,936,1000,1360), 52)
    elif layout == "before_after":
        before, after, label = [field(page,k) for k in ("before","after","after_label")]
        if before not in fact or (label == "原文" and after not in fact):
            raise ValueError("原文须有依据，补写须另标")
        for y, title, line, color in [(485,"原文",before,MUTED),(803,label,after,GREEN)]:
            draw.rectangle((80,y,89,y+236), fill=color)
            paragraph(draw, title, (126,y,1000,y+60), 40, color, "bold")
            paragraph(draw, line, (126,y+80,1000,y+264), 49)
        paragraph(draw, copy, (80,1130,1000,1370), 45)
    elif layout in ("diagram", "review"):
        rows = page.get("items")
        if not isinstance(rows, list) or not rows or any(not isinstance(x,str) or not x.strip() for x in rows):
            raise ValueError("需要非空 items")
        gap = 690//len(rows)
        if gap < 84:
            raise ValueError("条目太密，请拆页")
        for i, line in enumerate(rows):
            y = 488+i*gap
            if layout == "review":
                draw.rounded_rectangle((82,y+2,129,y+49), radius=5, outline=GREEN, width=5)
            else:
                draw.ellipse((86,y+10,123,y+47), fill=GREEN)
                if i+1 < len(rows):
                    draw.line((104,y+47,104,y+gap+10), fill=GREEN, width=4)
            paragraph(draw, line, (170,y,1000,y+gap-22), 52, INK, "bold")
        paragraph(draw, copy, (80,1190,1000,1380), 46, GREEN)
    else:
        paragraph(draw, copy, (80,555,1000,1340), 66)
    return out, evidence


def make(plan, number, output):
    data = json.loads(Path(plan).read_text(encoding="utf-8-sig"))
    notes = data.get("notes") if isinstance(data, dict) else None
    if not isinstance(notes, list) or type(number) is not int or number < 1:
        raise ValueError("需要 notes 和正整数篇号")
    found = [n for n in notes if isinstance(n,dict) and n.get("number") == number]
    if len(found) != 1:
        raise ValueError("篇号重复或不存在")
    note = found[0]
    pages, sources = note.get("pages"), note.get("sources")
    if not isinstance(pages,list) or not pages or not isinstance(sources,dict) or not sources:
        raise ValueError("需要非空 pages 和 sources")
    if field(note,"cover") != field(pages[0],"heading"):
        raise ValueError("首图与封面短句不符")
    dest = Path(output)
    if dest.exists() or dest.is_symlink():
        raise ValueError("请给出新的图卡目录")
    dest.parent.mkdir(parents=True, exist_ok=True)
    report = {"note":note, "hashes":[], "screens":{}}
    with TemporaryDirectory(dir=dest.parent) as temp:
        stage = Path(temp)/"media"
        (stage/"preview").mkdir(parents=True)
        for i,page in enumerate(pages,1):
            card, proof = render(page,sources,Path(plan).resolve().parent,i,len(pages))
            path = stage/f"{i:02d}.png"
            card.save(path)
            card.resize((360,480), Image.Resampling.LANCZOS).save(stage/"preview"/path.name)
            report["hashes"].append(hashlib.sha256(path.read_bytes()).hexdigest())
            if proof:
                report["screens"][path.name] = proof
        (stage/"review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        stage.rename(dest)
    return dest
