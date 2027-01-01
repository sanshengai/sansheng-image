"""测试默认与本机环境隔离：不使用真实的 Codex 登录，也不读本机私有档。个别测试需要时自行覆盖。"""
import pytest


@pytest.fixture(autouse=True)
def _no_real_codex(tmp_path, monkeypatch):
    monkeypatch.setenv("SANSHENG_IMAGE_CODEX", "/nonexistent/codex")
    monkeypatch.setenv("SANSHENG_IMAGE_COOLDOWN_PATH", str(tmp_path / "test-cooldown.json"))
    try:
        from stylebook.backends import providers
        providers._CODEX_LOGIN.clear()
    except Exception:  # 导入路径尚未就绪的测试文件里忽略
        pass


@pytest.fixture(autouse=True)
def _single_review_sample(monkeypatch):
    """历史测试按「一次请求一次结论」写成；多次采样聚合的行为在 test_qa_review_reliability.py 里显式开启。"""
    monkeypatch.setenv("SANSHENG_IMAGE_QA_SAMPLES", "1")


@pytest.fixture(scope="module")
def gallery_swatches():
    """只用经正式清单核验的原始 WebP。公开包离线时保留完整真实清单。"""
    import os
    from pathlib import Path
    from stylebook import build as BD

    cards = BD.palette_showcase()["swatch_cards"]
    if not BD.swatch_images(cards):
        return None
    return Path(os.environ.get(BD.SWATCH_DIR_ENV, BD.DEFAULT_SWATCH_DIR)).expanduser()
