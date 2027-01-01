"""Proof a single, high-contrast line of real lettering, one glyph at a time."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stylebook.overlay import local_asset, local_face

ASPECT_TOLERANCE = 0.005
OUTSIDE_DELTA_THR = 50
OUTSIDE_AREA_LIMIT = 0.015
OUTSIDE_PEAK_LIMIT = 0.08
OUTSIDE_MEAN_LIMIT = 28.0


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def prepare(project, folder, *, require_receipt=False):
    project, folder = Path(project), Path(folder)
    spec = json.loads(project.read_text(encoding="utf8"))
    text, size = spec["text"], spec["size"]
    gap = spec.get("gap", size // 10)
    if not text.strip() or len(text) > 60 or not 32 <= size <= 2048 or gap < 0 or any(
            c.isspace() and c != " " for c in text):
        raise ValueError("Expected one short line at 32–2048 px with nonnegative spacing")
    face, meta = local_face(project.parent, spec["font_file"], text)
    source_font = local_asset(project.parent, spec["font_file"])
    receipt = source_font.with_name("receipt.json")
    if receipt.is_symlink():
        raise ValueError("Linked receipt refused")
    if require_receipt and not receipt.is_file():
        raise ValueError("Missing modification receipt (receipt.json); --require-receipt enforced")
    if receipt.exists():
        r = json.loads(receipt.read_text(encoding="utf8"))
        if (r.get("modify") is not True or r.get("rights", {}).get("modify") is not True
                or r.get("for") not in ("image", "video") or r.get("text") != text
                or r.get("sha256") != meta["sha256"]
                or (r.get("file") is not None and r.get("file") != source_font.name)):
            raise ValueError("Modification consent, use, exact text or file digest missing")
    face = face.font_variant(size=size)
    bg = Image.open(local_asset(project.parent, spec["background"])).convert("RGBA")
    if bg.getchannel("A").getextrema()[0] < 255:
        raise ValueError("Opaque background required")
    color = ImageColor.getrgb(spec["color"])
    if len(color) != 3:
        raise ValueError("Opaque letters required")
    tone = Image.new("RGB", (1, 1), color).convert("L").getpixel((0, 0))
    w, h = bg.size
    glyphs, x = [], 0
    for c in text:
        if not c.isspace():
            left, top, right, bottom = face.getbbox(c, anchor="ls")
            glyphs.append((c, x, (x + left, top, x + right, bottom)))
        x += round(face.getlength(c)) + gap
    dx = (w - glyphs[0][2][0] - glyphs[-1][2][2]) // 2
    dy = (h - min(g[2][1] for g in glyphs) - max(g[2][3] for g in glyphs)) // 2
    layer = Image.new("RGBA", bg.size)
    draw = ImageDraw.Draw(layer)
    boxes = []
    for c, x, (a, b, d, e) in glyphs:
        bounds = [a + dx, b + dy, d + dx, e + dy]
        if min(bounds[:2]) < 1 or bounds[2] >= w or bounds[3] >= h:
            raise ValueError("Title does not fit")
        draw.text((x + dx, dy), c, font=face, anchor="ls", fill=color)
        boxes.append({"char": c, "box": bounds})
    alpha = layer.getchannel("A")
    pad = size // 7
    for i, obj in enumerate(boxes):
        a, b, d, e = obj["box"]
        left = boxes[i-1]["box"][2] if i else 0
        right = boxes[i+1]["box"][0] if i+1 < len(boxes) else w
        if left > a or right < d:
            raise ValueError("Overlapping letter boxes; increase spacing")
        region = [max(a-pad, (a+left)//2), max(0, b-pad),
                  min(d+pad, (d+right)//2), min(h, e+pad)]
        lo, hi = bg.crop(region).convert("L").getextrema()
        if (lo - tone < 80 and tone - hi < 80) or alpha.crop(region).getextrema()[1] < 128:
            raise ValueError("Empty glyph or insufficient contrast")
        obj.update(region=region, light=tone > hi, threshold=(tone+(hi if tone > hi else lo))/2)
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "glyph_boxes.json").exists():
        raise ValueError("Proof already exists; use a new directory")
    base, mask = folder/"base_overlay.png", folder/"letters.png"
    Image.alpha_composite(bg, layer).convert("RGB").save(base)
    layer.save(mask)
    dump(folder/"glyph_boxes.json", dict(text=text, size=size, glyphs=boxes,
         font_sha256=meta["sha256"], base=digest(base), mask=digest(mask)))


def _expand(mask, radius):
    return np.array(Image.fromarray(mask.astype("uint8")).filter(
        ImageFilter.MaxFilter(2 * radius + 1)), dtype=bool)


def _peak(mask, size):
    # Maximum local damage even if a missing short stroke barely affects whole-glyph IoU.
    k = min(*mask.shape, max(4, round(size * .055)))
    s = np.pad(mask, ((1, 0), (1, 0))).cumsum(0, dtype=int).cumsum(1)
    return float((s[k:, k:] - s[:-k, k:] - s[k:, :-k] + s[:-k, :-k]).max()) / (k*k)


def _outside_anomaly(base_img, edited_img, glyphs, size):
    """Detect stray text, high-contrast strokes or large color smears outside all glyph regions."""
    b = np.asarray(base_img.convert("RGB"), dtype=np.int16)
    c = np.asarray(edited_img.convert("RGB"), dtype=np.int16)
    h, w, _ = b.shape
    outside = np.ones((h, w), dtype=bool)
    for g in glyphs:
        a, y0, x1, y1 = g["region"]
        outside[y0:y1, a:x1] = False
    if not outside.any():
        return dict(changed_fraction=0.0, local_peak=0.0, mean_delta=0.0, reasons=[])
    delta = np.abs(c - b).max(axis=2)
    changed = (delta > OUTSIDE_DELTA_THR) & outside
    area = float(changed.sum() / outside.sum())
    mean_delta = float(delta[outside].mean())
    k = min(h, w, max(16, min(48, round(size * 0.20))))
    s = np.pad(changed, ((1, 0), (1, 0))).cumsum(0, dtype=int).cumsum(1)
    local_peak = float((s[k:, k:] - s[:-k, k:] - s[k:, :-k] + s[:-k, :-k]).max()) / (k * k)
    reasons = [name for bad, name in (
        (area > OUTSIDE_AREA_LIMIT, "background_area"),
        (local_peak > OUTSIDE_PEAK_LIMIT, "background_mark"),
        (mean_delta > OUTSIDE_MEAN_LIMIT, "background_shift"),
    ) if bad]
    return dict(changed_fraction=round(area, 5), local_peak=round(local_peak, 5),
                mean_delta=round(mean_delta, 2), reasons=reasons)


def score(alpha, candidate, glyph, size):
    region = glyph["region"]
    ref = np.asarray(alpha.crop(region)) >= 128
    pixels = np.asarray(candidate.crop(region))
    ink = pixels > glyph["threshold"] if glyph["light"] else pixels < glyph["threshold"]
    if not ref.any():
        raise ValueError("Empty reference mask")
    iou = float((ref & ink).sum() / (ref | ink).sum())
    tolerance = max(1, round(size * .006))
    lost = ref & ~_expand(ink, tolerance)
    extra = ink & ~_expand(ref, tolerance)
    loss, gain = float(lost.sum()/ref.sum()), float(extra.sum()/ref.sum())
    peak = _peak(lost | extra, size)
    reasons = [name for bad, name in ((iou < .88, "overlap"), (loss > .012, "missing"),
               (gain > .012, "added"), (peak > .23, "local damage")) if bad]
    return dict(char=glyph["char"], iou=round(iou, 5), missing=round(loss, 5),
                added=round(gain, 5), peak=round(peak, 5), reasons=reasons)


def check(folder, candidate):
    folder = Path(folder)
    base, layer = folder/"base_overlay.png", folder/"letters.png"
    # No automatic selection if the saved fallback itself is damaged.
    with Image.open(base) as original:
        original.verify()
    reasons, scores, chars = [], [], ""
    resampled_from = None
    outside = None
    edited_rgb = None
    try:
        manifest = json.loads((folder/"glyph_boxes.json").read_text(encoding="utf8"))
        if not isinstance(manifest, dict) or not isinstance(manifest.get("text"), str):
            raise ValueError("Missing proof manifest")
        if digest(base) != manifest["base"]:
            raise RuntimeError("Cannot fall back to a corrupted original")
        chars = "".join(manifest["text"].split())
        if not chars or "".join(g["char"] for g in manifest["glyphs"]) != chars:
            raise ValueError("Missing glyph boxes")
        if digest(layer) != manifest["mask"]:
            raise ValueError("Altered mask")
        ref = Image.open(layer).getchannel("A")
        if not candidate:
            raise ValueError("Empty candidate")
        edited = Image.open(candidate).convert("RGBA")
        if edited.getchannel("A").getextrema()[0] < 255:
            raise ValueError("Wrong dimensions or transparency")
        cw, ch = edited.size
        rw, rh = ref.size
        if (cw, ch) != (rw, rh):
            if cw <= 0 or ch <= 0 or abs((cw / ch) - (rw / rh)) / (rw / rh) > ASPECT_TOLERANCE:
                raise ValueError("Wrong dimensions or transparency")
            resampled_from = [cw, ch]
            edited_rgb = edited.convert("RGB").resize((rw, rh), Image.Resampling.LANCZOS)
        else:
            edited_rgb = edited.convert("RGB")
        gray = edited_rgb.convert("L")
        right = 0
        for i, glyph in enumerate(manifest["glyphs"]):
            a, b, c, d = glyph["region"]
            if not (right <= a < c <= ref.width and 0 <= b < d <= ref.height):
                raise ValueError("Invalid or overlapping regions")
            right = c
            row = score(ref, gray, glyph, manifest["size"])
            scores.append(row)
            if row["reasons"]:
                reasons.append(f"{i+1} {row['char']} " + ", ".join(row["reasons"]))
        with Image.open(base) as base_img:
            outside = _outside_anomaly(base_img, edited_rgb, manifest["glyphs"], manifest["size"])
        if outside["reasons"]:
            reasons.append("outside " + ", ".join(outside["reasons"]))
    except (ValueError, OSError, TypeError, KeyError, IndexError, Image.DecompressionBombError) as e:
        reasons.append(f"Invalid proof or input: {e}")
        scores.extend(dict(char=c, iou=None, reasons=["unavailable"]) for c in chars[len(scores):])
    selected = folder/"selected.png"
    if reasons:
        selected.write_bytes(base.read_bytes())
    else:
        edited_rgb.save(selected)
    result = dict(fallback=bool(reasons), reasons=reasons, scores=scores, sha256=digest(selected))
    if outside is not None:
        result["outside"] = outside
    if resampled_from is not None:
        result["resampled_from"] = resampled_from
    dump(folder/"report.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("project", type=Path)
    prep.add_argument("folder", type=Path)
    prep.add_argument("--require-receipt", action="store_true",
                      help="Require a valid receipt.json alongside font_file")
    audit = commands.add_parser("check")
    audit.add_argument("folder", type=Path)
    audit.add_argument("candidate", nargs="?")
    args = parser.parse_args()
    if args.operation == "prepare":
        prepare(args.project, args.folder, require_receipt=args.require_receipt)
    else:
        result = check(args.folder, args.candidate)
        print(json.dumps(result, ensure_ascii=False))
        sys.exit(2 if result["fallback"] else 0)
