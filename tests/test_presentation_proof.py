"""Offline tests. The tiny artificial face is generated in a temporary directory."""
from pathlib import Path
import json
import struct
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops, ImageDraw
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from stylebook import make, plan, pptx_build, textspec


@pytest.fixture
def face(tmp_path):
    pytest.importorskip("fontTools")
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    fb = FontBuilder(1000, isTTF=True)
    cm = {ord(c): "uni%04X" % ord(c) for c in "甲乙丙丁• "}
    names = [".notdef", *cm.values()]
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap(cm)
    glyphs = {}
    for n, name in enumerate(names):
        pen = TTGlyphPen(None)
        if n and name != cm[32]:
            x = 50 + 100*n
            for a, b, c, d in [(x, 0, x+140, 510), (50, 600, 940, 760)]:
                pen.moveTo((a, b))
                pen.lineTo((a, d))
                pen.lineTo((c, d))
                pen.lineTo((c, b))
                pen.closePath()
        glyphs[name] = pen.glyph()
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({k: (1000, 50) for k in names})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable(dict(familyName="Proof", styleName="Regular", fullName="Proof Regular",
                           psName="Proof-Regular", version="Version 1.0"))
    fb.setupOS2(fsType=0)
    fb.setupPost()
    fb.setupMaxp()
    fb.save(tmp_path / "demo.ttf")
    return tmp_path


def deck(face, **opts):
    pytest.importorskip("pptx")
    return pptx_build.build(dict(items=[dict(id="first", background="plain",
        rendered_text=[dict(role="title", text="甲"), dict(role="body", text="乙")],
        slide_points=["丙"], columns=[["甲"], ["乙"]], table=[["丙", "丁"], ["甲", "乙"]])],
        **opts), face, face/"file.pptx", base_path=face)


@pytest.mark.parametrize("mode", ["editable", "image"])
def test_fonts_and_content(face, mode):
    pptx = pytest.importorskip("pptx")
    from lxml.etree import fromstring
    output = deck(face, title_font_file="demo.ttf", body_font_file="demo.ttf", title_mode=mode)
    with ZipFile(output) as z:
        root = fromstring(z.read("ppt/slides/slide1.xml"))
        for props in root.findall(".//{*}p") + root.findall(".//{*}r"):
            child = props.find("{*}pPr/{*}defRPr") if props.tag.endswith("}p") else props.find("{*}rPr")
            for a in ("latin", "ea", "cs"):
                assert child.find("{*}" + a).get("typeface") == "Proof"
        assert len(root.findall(".//{*}tc")) == 4
        text = [x.text for x in root.findall(".//{*}t")]
        assert "乙" in text and "• 丙" in text and "丁" in text
        if mode == "image":
            assert root.find(".//{*}pic/{*}nvPicPr/{*}cNvPr").get("descr") == "甲"
            assert "甲" in z.read("ppt/notesSlides/notesSlide1.xml").decode()
        assert b"embeddedFontLst" in z.read("ppt/presentation.xml")
        assert b"fonts/font1.fntdata" in z.read("ppt/_rels/presentation.xml.rels")
        assert b"application/x-fontdata" in z.read("[Content_Types].xml")
        data = z.read("ppt/fonts/font1.fntdata")
        raw = (face/"demo.ttf").read_bytes()
        assert struct.unpack_from("<III", data) == (len(data), len(raw), 0x20001)
        assert data.endswith(raw)
    assert len(pptx.Presentation(output).slides) == 1


@pytest.mark.parametrize("name", ["", "../demo.ttf", "missing.ttf", "/absolute", "C:\\outside.ttf"])
def test_refuse_bad_paths(face, name):
    with pytest.raises(ValueError):
        deck(face, title_font_file=name)
    assert not (face/"file.pptx").exists()


def test_no_font_legacy(face):
    with ZipFile(deck(face)) as z:
        assert b"embeddedFontLst" not in z.read("ppt/presentation.xml")
        assert b"PingFang SC" in z.read("ppt/slides/slide1.xml")
    assert pptx_build.slide_text({"what": "Title", "points": ["Item"]}) == ("Title", ["Item"])


def test_missing_glyph_and_fs_type(face):
    pytest.importorskip("pptx")
    from fontTools.ttLib import TTFont
    from stylebook.pptx_fonts import read_face
    with pytest.raises(ValueError):
        read_face(face, "demo.ttf", "无")
    font = TTFont(face/"demo.ttf")
    font["OS/2"].fsType = 4
    font.save(face/"restricted.ttf")
    with pytest.raises(ValueError, match="fsType"):
        deck(face, body_font_file="restricted.ttf")


def test_slide_copy_is_not_a_prompt(tmp_path):
    text = dict(mode="overlay", reserve="left third", items=[dict(role="title", text="春天来信"),
                dict(role="body", text="两只燕子")])
    brief = dict(version=1, scene="ppt", style="C42", format="ppt", use_anchor=False,
                 reason="留白方便编辑", items=[dict(position="cover", message="讲给家长",
                 visual="Two birds on the branch", points=["燕子归来"], text=text)])
    task = make.prepare(brief, base_path=tmp_path)["tasks"][0]
    prompt = task["compiled"]["prompt"]
    assert "left third" in prompt and "Two birds" in prompt
    assert not any(s in prompt for s in ("讲给家长", "两只燕子", "燕子归来", "春天来信"))
    assert task["manifest"]["text"] == text
    # P0-1: full multi-char title mixed into visual must raise instead of silently rewriting.
    leaky = json.loads(json.dumps(brief))
    leaky["items"][0]["visual"] = "Two birds on the branch 春天来信"
    with pytest.raises(ValueError, match="混入页面文案"):
        make.prepare(leaky, base_path=tmp_path)
    spec = dict(style={"code": "C42"}, scene="ppt", format="ppt",
                items=[dict(id="cover", subject="birds", form="scene", text=text)])
    assert plan.manifests(spec)[0]["scene"] == "ppt"
    for change in ({"reserve": ""}, {"items": [*text["items"], {"text": "甲", "box": []}]}):
        assert not textspec.illustration("ppt", "ppt", {**text, **change})
    with pytest.raises(make.BriefError):
        make.prepare({**brief, "scene": "wxillus", "format": "article-illustration"}, base_path=tmp_path)


def test_p0_1_never_rewrites_subject_or_reserve():
    from stylebook import compile as CP
    cases = [
        ("AI", "A train crossing a bridge in heavy rain, 12 birds", "the left 40%"),
        ("1", "A train crossing a bridge in heavy rain, 12 birds", "the left 40%"),
        ("AI", "A Indian boy waves", "the left 40%"),
        ("水", "阳光下的孩子在水边看水鸟", "the left 40%"),
        ("40%", "The left side is calm, 40% sky", "the left 40%"),
    ]
    for copy_text, subject, reserve in cases:
        manifest = dict(
            style="C42", format="ppt", model="gpt-image-2", scene="ppt", use_anchor=False,
            content=dict(subject=subject),
            text=dict(mode="overlay", reserve=reserve, items=[dict(role="title", text=copy_text)]),
        )
        cleaned = textspec.drawing_copy(manifest)
        assert cleaned["content"]["subject"] == subject
        assert cleaned["text"]["reserve"] == reserve
        compiled = CP.compile_manifest(manifest)
        assert subject in compiled.prompt and reserve in compiled.prompt
    # Whole-word multi-char copy inside subject or reserve still raises.
    for bad_title, bad_subj, bad_res in [
        ("春天来信", "Two birds under 春天来信 banner", "the left 40%"),
        ("春天来信", "Two birds on a branch", "left side for 春天来信"),
        ("AI", "A wooden sign with AI printed on it", "the left 40%"),
    ]:
        bad = dict(
            style="C42", format="ppt", model="gpt-image-2", scene="ppt", use_anchor=False,
            content=dict(subject=bad_subj),
            text=dict(mode="overlay", reserve=bad_res, items=[dict(role="title", text=bad_title)]),
        )
        with pytest.raises(CP.CompileError, match="混入页面文案"):
            CP.compile_manifest(bad)


def test_p0_2_drawing_copy_preserves_fixes_and_visual_fields():
    from stylebook import compile as CP
    manifest = dict(
        style="C42", format="ppt", model="gpt-image-2", scene="ppt", use_anchor=False,
        structure="compare", density="sparse",
        fixes=["Remove the stray letters on the wing"],
        content=dict(
            subject="A paper plane on a desk",
            camera={"shot": "closeup", "angle": "low angle"},
            lighting="golden hour light",
            background="plain linen wall",
            mood="quiet joy",
            inventory="two birds on a branch",
            relations="plane on the right half",
            characters=[{"id": "child", "desc": "young girl with bob hair"}],
            purpose="讲给家长",
            points=["页面要点不应进入提示词"],
        ),
        text=dict(mode="overlay", reserve="the left 40%", items=[dict(role="title", text="春天来信")]),
    )
    cleaned = textspec.drawing_copy(manifest)
    assert cleaned["fixes"] == ["Remove the stray letters on the wing"]
    assert cleaned["content"]["background"] == "plain linen wall"
    assert "points" not in cleaned["content"] and "purpose" not in cleaned["content"]
    prompt = CP.compile_manifest(manifest).prompt
    for kept in ("low angle", "golden hour light", "plain linen wall", "quiet joy",
                 "two birds on a branch", "plane on the right half", "young girl with bob hair",
                 "stray letters on the wing", "the left 40%"):
        assert kept in prompt, kept
    for stripped in ("春天来信", "讲给家长", "页面要点不应进入提示词"):
        assert stripped not in prompt, stripped


def test_p1_2_courseware_format_compatibility():
    text = dict(mode="overlay", reserve="left third", items=[dict(role="title", text="课堂观察")])
    for scene in ("tb-vocab", "board", "ppt"):
        p = {
            "scene": scene, "format": "courseware",
            "style": {"code": "C42", "source": "explicit", "why": "课件插画留白方便排字"},
            "items": [{
                "id": "01", "position": "第 1 页", "shape": "story", "form": "scene",
                "what": "纸飞机实验", "subject": "A paper plane on a classroom desk",
                "why": "这一页用直观场景帮助学生理解实验步骤", "text": text,
            }],
        }
        errs, _warns = plan.check(p)
        assert errs == [], (scene, errs)
    # Ordinary article illustration without boxes is still rejected.
    art = {
        "scene": "wxillus", "format": "article-illustration",
        "style": {"code": "C42", "source": "explicit", "why": "文章配图使用该画风"},
        "items": [{
            "id": "01", "position": "「这一段讲完之后」之后", "shape": "story", "form": "scene",
            "what": "纸飞机", "subject": "A paper plane",
            "why": "这一段需要场景图帮读者建立画面感", "text": text,
        }],
    }
    errs, _ = plan.check(art)
    assert any("box" in e for e in errs)


def test_p1_3_legacy_pptx_compat(face):
    pptx = pytest.importorskip("pptx")
    Image.new("RGB", (160, 90), "white").save(face / "1.png")
    Image.new("RGB", (160, 90), "white").save(face / "2.png")
    # 1) body duplicates points -> deduplicated; 2) slide_points overrides points; 3) integer id -> str
    cfg = dict(items=[
        dict(id=1, what="说明", points=["先猜", "再试"],
             text=dict(items=[dict(role="title", text="标题"),
                              dict(role="body", text="先猜"), dict(role="body", text="再试")])),
        dict(id=2, what="标题二", points=["画面必要事实"], slide_points=["页面要点"]),
    ])
    out = pptx_build.build(cfg, face, face / "compat.pptx", base_path=face)
    prs = pptx.Presentation(out)
    s1_text = [s.text_frame.text for s in prs.slides[0].shapes if s.has_text_frame]
    assert s1_text == ["标题", "先猜\n再试"]
    s2_text = [s.text_frame.text for s in prs.slides[1].shapes if s.has_text_frame]
    assert s2_text == ["标题二", "• 页面要点"]
    with pytest.raises(ValueError, match="id"):
        pptx_build.build(dict(items=[dict(id=True, background="plain", what="标题")]),
                         face, face / "bad_bool.pptx", base_path=face)


def test_p1_4_pptx_table_overflow_rejected(face):
    pytest.importorskip("pptx")
    big_rows = [["序号", "项目", "结论"]] + [[str(i), f"第{i}项", "通过"] for i in range(1, 25)]
    cfg = dict(items=[dict(id="big", background="plain", layout="wide", title="超长表格", table=big_rows)])
    with pytest.raises(ValueError, match="拆页"):
        pptx_build.build(cfg, face, face / "overflow.pptx", base_path=face)
    assert not (face / "overflow.pptx").exists()


def test_p1_5_require_receipt_switch(face):
    pytest.importorskip("pptx")
    pytest.importorskip("numpy")
    import hashlib
    from stylebook import texture
    sha = hashlib.sha256((face / "demo.ttf").read_bytes()).hexdigest()
    # PPT without receipt: default passes, --require-receipt refuses.
    deck(face, body_font_file="demo.ttf")
    with pytest.raises(ValueError, match="receipt"):
        pptx_build.build(dict(items=[dict(id="first", background="plain", title="甲")],
                              title_font_file="demo.ttf"), face, face / "req.pptx",
                         base_path=face, require_receipt=True)
    (face / "receipt.json").write_text(json.dumps({
        "file": "demo.ttf", "sha256": sha, "for": "ppt", "rights": {"ppt": True},
    }))
    assert pptx_build.build(dict(items=[dict(id="first", background="plain", title="甲")],
                                 title_font_file="demo.ttf"), face, face / "req_ok.pptx",
                            base_path=face, require_receipt=True).is_file()
    (face / "receipt.json").unlink()
    # Texture without receipt: default passes, --require-receipt refuses.
    Image.new("RGB", (520, 170), "ivory").save(face / "paper2.png")
    (face / "proj2.json").write_text(json.dumps(dict(
        text="甲乙丙丁", font_file="demo.ttf", background="paper2.png", size=100, color="#131716")))
    with pytest.raises(ValueError, match="receipt"):
        texture.prepare(face / "proj2.json", face / "p_req", require_receipt=True)
    (face / "receipt.json").write_text(json.dumps({
        "file": "demo.ttf", "sha256": sha, "for": "video", "text": "甲乙丙丁",
        "modify": True, "rights": {"modify": True},
    }))
    texture.prepare(face / "proj2.json", face / "p_req_ok", require_receipt=True)
    assert (face / "p_req_ok" / "base_overlay.png").is_file()


@pytest.fixture
def proof(face):
    pytest.importorskip("numpy")
    from stylebook import texture
    spec = dict(text="甲乙丙丁", font_file="demo.ttf", background="paper.png", size=100, color="#131716")
    Image.new("RGB", (520, 170), "ivory").save(face/"paper.png")
    (face/"project.json").write_text(json.dumps(spec))
    texture.prepare(face/"project.json", face/"proof")
    return face/"proof"


@pytest.mark.parametrize("case", ["mild", "shift", "erased", "missing", "extra", "wrong",
                                  "empty", "blank", "zero", "resize", "transparent", "boxes", "mask"])
def test_texture(proof, case):
    from stylebook import texture
    source = proof/"base_overlay.png"
    meta = proof/"glyph_boxes.json"
    m = json.loads(meta.read_text())
    pic = Image.open(source).convert("RGB")
    a, b, r, d = m["glyphs"][1]["box"]
    draw = ImageDraw.Draw(pic)
    if case == "mild":
        pic = pic.point(lambda x: min(255, x+11))
    elif case == "erased":
        draw.rectangle((a, b, r, d), fill="ivory")
    elif case == "missing":
        draw.rectangle((a+10, b, a+24, b+13), fill="ivory")
    elif case == "extra":
        draw.rectangle((r-18, d-20, r-4, d), fill="black")
    elif case == "wrong":
        pic.paste(pic.crop(m["glyphs"][0]["box"]), (a, b))
    elif case == "shift":
        pic = ImageChops.offset(pic, 5, 2)
    elif case == "resize":
        pic = pic.resize((80, 80))
    elif case == "transparent":
        pic.putalpha(0)
    elif case == "blank":
        pic = Image.new("RGB", pic.size, "white")
    elif case == "boxes":
        meta.write_text(json.dumps({**m, "glyphs": []}))
    elif case == "mask":
        (proof/"letters.png").write_bytes(b"")
    target = proof/"candidate.png"
    pic.save(target)
    if case == "zero":
        target.write_bytes(b"")
    report = texture.check(proof, None if case == "empty" else target)
    assert report["fallback"] == (case != "mild")
    assert len(report["scores"]) == 4
    assert (proof/"selected.png").read_bytes() == (target if case == "mild" else source).read_bytes()
    if case in ("erased", "wrong", "missing", "extra"):
        assert [i for i,x in enumerate(report["scores"]) if x["reasons"]] == [1]


def test_texture_permissions(proof):
    from stylebook import texture
    (proof.parent/"receipt.json").write_text("{}")
    with pytest.raises(ValueError, match="consent"):
        texture.prepare(proof.parent/"project.json", proof.parent/"second")


def test_plate_prompt_is_exclusive():
    from stylebook.deck import check_prompt
    card = dict(text_mode="plate_overlay", rendered_text=[dict(role="title", text="四月晴天")])
    assert not check_prompt(card, "No writing, leave the left half empty.")
    assert check_prompt(card, "A painted sign 四月 晴天")
    assert check_prompt(card, "")
    # P0-1 same-source false positive checks
    assert not check_prompt(dict(text_mode="plate_overlay", rendered_text=[dict(role="title", text="AI")]),
                            "A train crossing a bridge in heavy rain, 12 birds")
    assert not check_prompt(dict(text_mode="plate_overlay", rendered_text=[dict(role="title", text="AI")]),
                            "A Indian boy waves")
    assert not check_prompt(dict(text_mode="plate_overlay", rendered_text=[dict(role="title", text="水")]),
                            "阳光下的孩子在水边看水鸟")
    assert not check_prompt(dict(text_mode="plate_overlay", rendered_text=[dict(role="title", text="40%")]),
                            "Leave the left 40% clean")
    assert check_prompt(dict(text_mode="plate_overlay", rendered_text=[dict(role="title", text="AI")]),
                        "A poster with AI printed on it")


def test_p1_7_and_p1_8_texture_aspect_align_and_outside_anomaly(proof, face):
    from stylebook import texture
    base = Image.open(proof / "base_overlay.png").convert("RGB")
    # P1-7: same aspect ratio within 0.5% auto-aligns and records resampled_from
    scaled = base.resize((416, 136), Image.Resampling.LANCZOS)
    c_scale = proof / "scaled.png"
    scaled.save(c_scale)
    rep = texture.check(proof, c_scale)
    assert not rep["fallback"] and rep["resampled_from"] == [416, 136]
    # Wrong aspect ratio (>0.5%) is still rejected
    skew = base.resize((520, 185), Image.Resampling.LANCZOS)
    c_skew = proof / "skew.png"
    skew.save(c_skew)
    assert texture.check(proof, c_skew)["fallback"]
    # P1-8: stray strokes / text outside glyph boxes must be rejected
    stray = base.copy()
    ImageDraw.Draw(stray).rectangle((8, 6, 48, 22), fill=(15, 15, 15))
    c_stray = proof / "stray.png"
    stray.save(c_stray)
    rep_stray = texture.check(proof, c_stray)
    assert rep_stray["fallback"] and any("outside" in r for r in rep_stray["reasons"])
    assert (proof / "selected.png").read_bytes() == (proof / "base_overlay.png").read_bytes()
    # P1-8: red color block outside glyph boxes must be rejected
    red = base.copy()
    ImageDraw.Draw(red).rectangle((0, 0, 50, 170), fill=(200, 0, 0))
    c_red = proof / "red.png"
    red.save(c_red)
    rep_red = texture.check(proof, c_red)
    assert rep_red["fallback"] and any("outside" in r for r in rep_red["reasons"])
    assert (proof / "selected.png").read_bytes() == (proof / "base_overlay.png").read_bytes()


def test_empty_proof(proof):
    from stylebook import texture
    (proof/"glyph_boxes.json").write_bytes(b"")
    assert texture.check(proof, proof/"base_overlay.png")["fallback"]
    assert (proof/"base_overlay.png").read_bytes() == (proof/"selected.png").read_bytes()


def test_refuse_other_purpose(face):
    pytest.importorskip("pptx")
    (face/"receipt.json").write_text("{}")
    with pytest.raises(ValueError, match="PPT"):
        deck(face, body_font_file="demo.ttf")


def test_static_only_for_embedding(face):
    from fontTools.fontBuilder import FontBuilder
    from fontTools.ttLib import TTFont
    from stylebook.pptx_fonts import read_face
    fb = FontBuilder(font=TTFont(face/"demo.ttf"))
    fb.setupFvar([("wght", 300, 400, 700, "Weight")], [])
    fb.save(face/"variable.ttf")
    with pytest.raises(ValueError, match="静态 TrueType"):
        read_face(face, "variable.ttf", "甲")


def test_cannot_replace_the_fallback(proof):
    from stylebook.texture import check
    source = proof/"base_overlay.png"
    source.write_bytes(source.read_bytes() + b"changed")
    with pytest.raises(RuntimeError, match="corrupted"):
        check(proof, None)
    assert not (proof/"selected.png").exists()
