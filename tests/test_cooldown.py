"""跨会话额度冷却账本与月度硬封顶分类的正反例测试。"""
from __future__ import annotations

import importlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture()
def env(tmp_path, monkeypatch):
    for k in (
        "GOOGLE_BASE_URL", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ARK_API_KEY", "ARK_BASE_URL",
        "DASHSCOPE_API_KEY", "DASHSCOPE_BASE_URL", "OPENROUTER_API_KEY",
        "SANSHENG_IMAGE_IGNORE_COOLDOWN", "SANSHENG_IMAGE_ALLOW_PAID_FALLBACK",
    ):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SANSHENG_IMAGE_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("SANSHENG_IMAGE_LOG_DIR", str(tmp_path / "logs"))
    monkeypatch.setenv("SANSHENG_IMAGE_COOLDOWN_PATH", str(tmp_path / "shared-cooldown.json"))
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    monkeypatch.chdir(tmp_path)
    import stylebook.backends.base as base
    importlib.reload(base)
    import stylebook.backends.cooldown as cd
    importlib.reload(cd)
    import stylebook.backends.providers as prov
    importlib.reload(prov)
    import stylebook.backends as b
    importlib.reload(b)
    return base, cd, b


def test_classify_quota_vs_transient_rate_limit():
    from stylebook.backends.base import classify
    e1 = classify(429, '{"error":{"code":"insufficient_quota","message":"You exceeded your current quota"}}')
    assert e1.kind == "quota" and not e1.retryable
    e2 = classify(400, '{"error":{"code":"billing_hard_limit_reached","message":"Billing hard limit has been reached"}}')
    assert e2.kind == "quota" and not e2.retryable
    # 反例：普通瞬时限流仍属于可重试 busy
    e3 = classify(429, '{"error":{"message":"Rate limit reached, please try again soon"}}')
    assert e3.kind == "busy" and e3.retryable


def test_monthly_reset_across_year_boundary(env):
    _, cd, _ = env
    dec_now = datetime(2026, 12, 21, 7, 30, 0, tzinfo=timezone.utc)
    entry = cd.record_quota_error("openai", "billing_hard_limit_reached", now_utc=dec_now)
    assert entry["until_utc"] == "2027-01-01T00:00:00+00:00"
    assert cd.active_cooldown("openai", now_utc=dec_now) is not None
    # 次月 1 日 00:00:00Z 到期后自动失效
    jan_now = datetime(2027, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    assert cd.active_cooldown("openai", now_utc=jan_now) is None


def test_short_quota_defaults_to_60_minutes_and_corrupt_file_fails_safe(env, tmp_path):
    _, cd, _ = env
    # 损坏或空账本文件不会崩溃（fail-safe 空表）
    cd.ledger_path().write_text("{not valid json", encoding="utf-8")
    assert cd.list_active() == {}

    now = datetime(2026, 12, 21, 8, 0, 0, tzinfo=timezone.utc)
    entry = cd.record_quota_error("codex", "Codex image usage limit reached", now_utc=now)
    assert entry["until_utc"] == "2026-12-21T09:00:00+00:00"
    assert cd.active_cooldown("codex", now_utc=now)["remaining_minutes"] == 61


def test_generate_quota_marks_cooldown_and_blocks_subsequent_calls(env, tmp_path, monkeypatch):
    _, cd, B = env
    calls = []

    def fail_quota(*a, **k):
        calls.append(1)
        raise B.BackendError("quota", "billing_hard_limit_reached", retryable=False, status=429)

    monkeypatch.setitem(B.PROVIDERS["openai"], "fn", fail_quota)
    with pytest.raises(B.BackendError) as exc:
        B.generate("p", tmp_path / "o1.png", size=(1024, 1024), provider="openai", sleep=lambda _: None)
    assert exc.value.kind == "quota" and len(calls) == 1
    assert cd.active_cooldown("openai") is not None

    # 第二次直接被冷却拦截，不触达网络函数
    with pytest.raises(B.BackendError) as exc2:
        B.generate("p", tmp_path / "o2.png", size=(1024, 1024), provider="openai", sleep=lambda _: None)
    assert exc2.value.kind == "quota" and "额度冷却中" in str(exc2.value) and len(calls) == 1

    # 设置环境变量可显式单次绕过冷却
    monkeypatch.setenv("SANSHENG_IMAGE_IGNORE_COOLDOWN", "1")
    monkeypatch.setitem(B.PROVIDERS["openai"], "fn", lambda *a, **k: b"PNG")
    res = B.generate("p", tmp_path / "o3.png", size=(1024, 1024), provider="openai", sleep=lambda _: None)
    assert res.provider == "openai" and (tmp_path / "o3.png").read_bytes() == b"PNG"


def test_choose_skips_cooled_provider_in_auto_discovery_without_silent_paid_escalation(env, tmp_path, monkeypatch):
    _, cd, B = env
    monkeypatch.setattr(B._providers, "codex_ready", lambda: True)
    # 严守零静默扣费：免费 codex 冷却时，未开启 allow_paid_fallback 绝不静默切到付费 openai
    cd.mark("codex", minutes=60, reason="codex quota")
    with pytest.raises(B.BackendError) as exc:
        B.choose()
    assert exc.value.kind == "quota" and "codex" in str(exc.value)

    # 显式开启 allow_paid_fallback 后，generate() 自动顺延到未冷却的 openai 并写入 fallback_to 日志
    B.save_config({"allow_paid_fallback": True})
    monkeypatch.setitem(B.PROVIDERS["openai"], "fn", lambda *a, **k: b"PNG")
    res = B.generate("p", tmp_path / "fb.png", size=(1024, 1024), sleep=lambda _: None)
    assert res.provider == "openai"
    logs = [json.loads(line) for line in (tmp_path / "logs" / "cost.jsonl").read_text().splitlines()]
    assert any(r.get("fallback_to") == "openai" for r in logs)

    # 若 openai 也冷却，则顺延链路也安全停止
    cd.mark("openai", monthly_reset=True, reason="billing_hard_limit_reached")
    with pytest.raises(B.BackendError) as exc2:
        B.generate("p", tmp_path / "fb2.png", size=(1024, 1024), sleep=lambda _: None)
    assert exc2.value.kind == "quota"

    # 纯付费自动探测（本机无 codex 时）：openai 冷却则自动跳过并选未冷却的 gemini
    monkeypatch.setattr(B._providers, "codex_ready", lambda: False)
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    B.save_config({})
    prov3, _ = B.choose()
    assert prov3 == "gemini"


def test_cli_cooldown_subcommand_roundtrip(env, capsys):
    import sb
    assert sb.main(["cooldown", "status"]) == 0
    out0 = json.loads(capsys.readouterr().out)
    assert out0["active"] == {}

    assert sb.main(["cooldown", "mark", "--provider", "openai", "--monthly-reset", "--reason", "hard limit"]) == 0
    out1 = json.loads(capsys.readouterr().out)
    assert out1["marked"]["provider"] == "openai"
    assert out1["marked"]["until_utc"].endswith("-01T00:00:00+00:00")

    assert sb.main(["cooldown", "status"]) == 0
    out2 = json.loads(capsys.readouterr().out)
    assert "openai" in out2["active"]

    assert sb.main(["cooldown", "clear", "--provider", "openai"]) == 0
    out3 = json.loads(capsys.readouterr().out)
    assert out3["cleared"] == ["openai"]
