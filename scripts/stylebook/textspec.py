"""文字清单的原生字与后期精确排字分工。"""
from __future__ import annotations

import copy
import re

MODES = {"none", "native", "overlay", "hybrid"}

_ASCII_ALNUM = re.compile(r"[A-Za-z0-9]")
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+|\s+|[^\sA-Za-z0-9]")
_LETTER_OR_CJK = re.compile(r"[A-Za-z\u3400-\u9fff\uf900-\ufaff]")
_COPY_KEYS = frozenset({
    "title", "subtitle", "body", "points", "slide_points",
    "rendered_text", "columns", "table", "notes",
})
_CONTENT_COPY_KEYS = _COPY_KEYS | {"purpose"}


def native_items(spec: dict) -> list[dict]:
    items = spec.get("items") or []
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict) and item.get("render") == "native"] if spec.get("mode") == "hybrid" else items


def overlay_items(spec: dict) -> list[dict]:
    items = spec.get("items") or []
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict) and item.get("render") == "overlay"] if spec.get("mode") == "hybrid" else items


def validate_hybrid(spec: dict) -> list[str]:
    """混合模式须同时指定原生字与可排入成品的精确字。"""
    problems: list[str] = []
    if not isinstance(spec.get("reserve"), str) or not spec["reserve"].strip():
        problems.append("hybrid 须写 reserve，说明给精确文字预留的空白位置")
    items = spec.get("items")
    if not isinstance(items, list) or not items:
        return problems + ["hybrid 须提供 text.items"]
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            problems.append(f"hybrid 第 {i} 条须为对象")
            continue
        if item.get("render") not in ("native", "overlay"):
            problems.append(f"hybrid 第 {i} 条 render 只能是 native 或 overlay")
        if not isinstance(item.get("text"), str) or not item["text"].strip():
            problems.append(f"hybrid 第 {i} 条缺文字")
        if item.get("render") == "native" and "box" in item:
            problems.append(f"hybrid 第 {i} 条原生字不能带 box；box 只给后期叠字")
    if problems:
        return problems
    native, overlay = native_items(spec), overlay_items(spec)
    if not native or not overlay:
        problems.append("hybrid 须同时有 native 原生字和 overlay 精确叠字")
    if overlay:
        from .overlay import validate as validate_overlay
        problems.extend(validate_overlay({"mode": "overlay", "items": overlay}))
    return problems


def illustration(scene, fmt, text):
    """Only unboxed PPT/courseware copy with a declared reserve belongs to the deck builder."""
    items = text.get("items", [])
    return (fmt in ("ppt", "courseware")
            and text.get("mode") == "overlay" and isinstance(text.get("reserve"), str)
            and bool(text["reserve"].strip()) and isinstance(items, list)
            and not text.get("image_layers")
            and all(isinstance(x, dict) and "box" not in x and "font_file" not in x
                    and isinstance(x.get("text"), str) and x["text"].strip() for x in items))


def _copy_pattern(value: str) -> re.Pattern[str]:
    """Match slide copy without splitting ASCII words/numbers or matching inside longer tokens."""
    s = value.strip()
    tokens = _TOKEN_RE.findall(s)
    parts: list[str] = []
    prev_alnum = False
    had_space = False
    for tok in tokens:
        if tok.isspace():
            had_space = True
            continue
        is_alnum = bool(_ASCII_ALNUM.match(tok))
        if parts:
            if prev_alnum and is_alnum:
                parts.append(r"\s+" if had_space else "")
            else:
                parts.append(r"\s*")
        parts.append(re.escape(tok))
        prev_alnum = is_alnum
        had_space = False
    body = "".join(parts)
    if _ASCII_ALNUM.match(s[0]):
        body = r"(?<![A-Za-z0-9])" + body
    if _ASCII_ALNUM.match(s[-1]):
        body = body + r"(?![A-Za-z0-9])"
    return re.compile(body, re.I)


def _is_advisory_copy(value: str) -> bool:
    """Single characters and pure numbers/percentages warn only; never block or rewrite."""
    compact = "".join(value.split())
    return len(compact) <= 1 or not _LETTER_OR_CJK.search(compact)


def find_copy_leaks(copy_strings: list[str], *targets: str) -> tuple[list[str], list[str]]:
    """Return (blocking_leaks, advisory_warnings) found in targets without rewriting targets."""
    haystacks = [t for t in targets if isinstance(t, str) and t.strip()]
    errors: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()
    for raw in copy_strings:
        if not isinstance(raw, str):
            continue
        value = raw.strip()
        if not value or value in seen:
            continue
        seen.add(value)
        pattern = _copy_pattern(value)
        if any(pattern.search(h) for h in haystacks):
            if _is_advisory_copy(value):
                warnings.append(value)
            else:
                errors.append(value)
    return errors, warnings


def _strings_in(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, part in value.items():
            if key != "role":
                yield from _strings_in(part)
    elif isinstance(value, list):
        for part in value:
            yield from _strings_in(part)


def collect_slide_copy(obj: dict) -> list[str]:
    """Collect slide copy strings from either a manifest or a plan item."""
    text = obj.get("text") or {}
    content = obj.get("content") if isinstance(obj.get("content"), dict) else {}
    strings = [x["text"] for x in text.get("items", []) if isinstance(x, dict) and isinstance(x.get("text"), str)]
    for source in (obj, content):
        for key in ("title", "subtitle", "body", "points", "slide_points", "rendered_text", "columns", "table"):
            strings.extend(_strings_in(source.get(key)))
    return strings


def check_slide_leaks(obj: dict) -> tuple[list[str], list[str]]:
    """Check whether slide copy leaked into subject or reserve without modifying either."""
    content = obj.get("content") if isinstance(obj.get("content"), dict) else {}
    subject = content.get("subject", obj.get("subject", ""))
    reserve = (obj.get("text") or {}).get("reserve", "")
    return find_copy_leaks(collect_slide_copy(obj), subject, reserve)


def drawing_copy(manifest):
    """Deep-copy manifest with slide copy stripped by blacklist. Never rewrites visual fields."""
    copied = copy.deepcopy(manifest)
    content = copied.get("content")
    text = copied.get("text")
    subject = content.get("subject") if isinstance(content, dict) else ""
    reserve = text.get("reserve") if isinstance(text, dict) else ""
    if not isinstance(subject, str) or not subject.strip() or not isinstance(reserve, str) or not reserve.strip():
        raise ValueError("插画须独立提供无字画面描述和留白位置")
    errors, _warnings = find_copy_leaks(collect_slide_copy(manifest), subject, reserve)
    if errors:
        raise ValueError("画面描述或留白混入页面文案，请重写为无字画面描述：" + "、".join(errors))
    for key in _COPY_KEYS:
        copied.pop(key, None)
    for key in _CONTENT_COPY_KEYS:
        content.pop(key, None)
    copied["text"] = {"mode": "overlay", "reserve": reserve, "items": []}
    return copied
