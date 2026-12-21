"""跨进程/跨会话共享的生图额度冷却账本（纯标准库，无私有路径依赖）。

- 默认落盘 `~/.config/sansheng-image/cooldown.json`，可通过环境变量 `SANSHENG_IMAGE_COOLDOWN_PATH`
  指定自定义共享账本路径（例如多 Agent 共用同一冷却文件）。
- 遇到额度用尽 / 月度硬封顶错误时自动写入冷却截止时间，避免并发或后续任务重复盲撞；
  月度硬封顶（`billing_hard_limit_reached` / `insufficient_quota`）自动锁定至下月 1 日 `00:00:00Z`。
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MONTHLY_QUOTA_HINTS = (
    "billing_hard_limit",
    "billing hard limit",
    "insufficient_quota",
    "exceeded your current quota",
    "monthly limit",
    "monthly quota",
    "hard limit has been reached",
)

DEFAULT_COOLDOWN_MINUTES = 60


def ledger_path() -> Path:
    custom = os.environ.get("SANSHENG_IMAGE_COOLDOWN_PATH", "").strip()
    if custom:
        return Path(custom).expanduser()
    cfg_dir = Path(os.environ.get("SANSHENG_IMAGE_CONFIG_DIR", str(Path.home() / ".config" / "sansheng-image"))).expanduser()
    return cfg_dir / "cooldown.json"


def ignore_cooldown() -> bool:
    return os.environ.get("SANSHENG_IMAGE_IGNORE_COOLDOWN", "").strip().lower() in ("1", "true", "yes")


def next_month_reset_utc(now_utc: datetime | None = None) -> datetime:
    cur = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if cur.month == 12:
        return datetime(cur.year + 1, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    return datetime(cur.year, cur.month + 1, 1, 0, 0, 0, tzinfo=timezone.utc)


def _parse_iso(ts: str) -> datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _load_raw(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": 1, "providers": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {"version": 1, "providers": {}}
        provs = data.get("providers")
        if not isinstance(provs, dict):
            provs = {}
        return {**data, "providers": provs}
    except (OSError, ValueError):
        return {"version": 1, "providers": {}}


def _save_raw(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def active_cooldown(provider: str, *, now_utc: datetime | None = None) -> dict[str, Any] | None:
    """若 provider 当前在冷却窗口内，返回其记录；已过期或无记录返回 None。"""
    if ignore_cooldown():
        return None
    cur = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    data = _load_raw(ledger_path())
    row = data["providers"].get(provider)
    if not isinstance(row, dict):
        return None
    until = _parse_iso(str(row.get("until_utc") or ""))
    if until is None or until <= cur:
        return None
    rem_min = max(1, int((until - cur).total_seconds() // 60) + 1)
    return {
        "provider": provider,
        "until_utc": until.isoformat(timespec="seconds"),
        "remaining_minutes": rem_min,
        "reason": str(row.get("reason") or ""),
        "marked_at_utc": str(row.get("marked_at_utc") or ""),
    }


def list_active(*, now_utc: datetime | None = None) -> dict[str, dict[str, Any]]:
    cur = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    data = _load_raw(ledger_path())
    out: dict[str, dict[str, Any]] = {}
    for prov, row in data["providers"].items():
        if not isinstance(row, dict):
            continue
        until = _parse_iso(str(row.get("until_utc") or ""))
        if until is not None and until > cur:
            rem_min = max(1, int((until - cur).total_seconds() // 60) + 1)
            out[prov] = {
                "until_utc": until.isoformat(timespec="seconds"),
                "remaining_minutes": rem_min,
                "reason": str(row.get("reason") or ""),
                "marked_at_utc": str(row.get("marked_at_utc") or ""),
            }
    return out


def mark(
    provider: str,
    *,
    minutes: int | None = None,
    until_utc: str | None = None,
    monthly_reset: bool = False,
    reason: str = "",
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    cur = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    if monthly_reset:
        until = next_month_reset_utc(cur)
    elif until_utc:
        parsed = _parse_iso(until_utc)
        if parsed is None:
            raise ValueError(f"无法解析 ISO UTC 时间：{until_utc!r}")
        until = parsed
    else:
        mins = DEFAULT_COOLDOWN_MINUTES if minutes is None else int(minutes)
        if mins <= 0:
            raise ValueError("冷却分钟数必须大于 0")
        until = cur + timedelta(minutes=mins)

    path = ledger_path()
    data = _load_raw(path)
    entry = {
        "until_utc": until.isoformat(timespec="seconds"),
        "reason": (reason or "quota").strip()[:240],
        "marked_at_utc": cur.isoformat(timespec="seconds"),
    }
    data["providers"][provider] = entry
    data["updated_at_utc"] = cur.isoformat(timespec="seconds")
    _save_raw(path, data)
    return {"provider": provider, **entry}


def clear(provider: str | None = None) -> list[str]:
    path = ledger_path()
    data = _load_raw(path)
    if provider is None:
        removed = sorted(data["providers"].keys())
        data["providers"] = {}
    else:
        removed = [provider] if data["providers"].pop(provider, None) is not None else []
    data["updated_at_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _save_raw(path, data)
    return removed


def is_monthly_quota_error(message: str) -> bool:
    low = (message or "").lower()
    return any(h in low for h in MONTHLY_QUOTA_HINTS)


def record_quota_error(provider: str, message: str, *, now_utc: datetime | None = None) -> dict[str, Any]:
    """根据报错正文自动判定短时冷却或月度硬封顶冷却并写入账本。"""
    monthly = is_monthly_quota_error(message)
    return mark(
        provider,
        monthly_reset=monthly,
        minutes=None if monthly else DEFAULT_COOLDOWN_MINUTES,
        reason=(message or "quota")[:200],
        now_utc=now_utc,
    )
