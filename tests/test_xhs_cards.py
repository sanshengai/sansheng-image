import json
from pathlib import Path
import sys

from PIL import Image
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from stylebook.xhs_cards import make


def fixture(root):
    Image.new("RGB", (400,800), "white").save(root/"raw.png")
    sources = {
        "a":dict(type="exam", fact="甲地2019观察题", ref="样例", region="甲地", year="2019", name="观察题"),
        "b":dict(type="screen", fact="记录", ref="测试", file="raw.png", size=[400,800], caption="示意"),
        "c":dict(type="original", fact="起风了", ref="自拟"),
    }
    pages = [dict(layout="exam",source="a"),
             dict(layout="screen",source="b",crop=[0,200,400,400],focus=[20,30,140,70]),
             dict(layout="before_after",source="c",before="起风了",after="树梢动了",after_label="补写"),
             dict(layout="diagram",source="c",items=["观察","记下"]),
             dict(layout="review",source="c",items=["找动词"])]
    for p in pages:
        p.update(purpose="观察",heading="风在哪里",copy="找一处变化。")
    return dict(number=1,cover="风在哪里",sources=sources,pages=pages)


def run(root, note):
    path = root/"p.json"
    path.write_text(json.dumps({"notes":[note]}))
    return make(path,1,root/"out")


def test_mix_and_preview(tmp_path):
    note = fixture(tmp_path)
    out = run(tmp_path,note)
    assert len(list(out.glob("*.png"))) == 5
    with Image.open(out/"01.png") as card, Image.open(out/"preview"/"02.png") as thumb:
        assert card.size == (1080,1440) and thumb.size == (360,480)
    proof = json.loads((out/"review.json").read_text(encoding="utf-8"))["screens"]["02.png"]
    assert proof["display_size"] == [920,460]
    with pytest.raises(ValueError):
        run(tmp_path,note)


def test_bad_input(tmp_path):
    note = fixture(tmp_path)
    for bad in ({},dict(note,pages=[]),dict(note,sources={}),dict(note,cover="错序")):
        with pytest.raises(ValueError):
            run(tmp_path,bad)
    note["pages"] = [note["pages"][1]]
    note["sources"]["b"]["size"] = [401,800]
    with pytest.raises(ValueError, match="拉伸"):
        run(tmp_path,note)
    note["sources"]["b"]["size"] = [400,800]
    note["pages"][0]["focus"][3] = 500
    with pytest.raises(ValueError, match="越界"):
        run(tmp_path,note)
    (tmp_path/"raw.png").unlink()
    with pytest.raises(FileNotFoundError):
        run(tmp_path,note)
    assert not (tmp_path/"out").exists()
