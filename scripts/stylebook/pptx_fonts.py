"""Complete static TrueType faces in uncompressed Embedded OpenType containers."""
import hashlib
import io
import struct

from .overlay import local_asset, local_face


def read_face(root, value, text, editable=True, *, require_receipt=False):
    from fontTools.ttLib import TTFont
    face, meta = local_face(root, value, text)
    source = local_asset(root, value)
    raw = source.read_bytes()
    receipt = source.with_name("receipt.json")
    if receipt.is_symlink():
        raise ValueError("回执不能是链接")
    if require_receipt and not receipt.is_file():
        raise ValueError("缺少 PPT 字体回执 receipt.json（已启用 --require-receipt）")
    if receipt.exists():
        import json
        record = json.loads(receipt.read_text(encoding="utf8"))
        if (record.get("file") != source.name or record.get("sha256") != meta["sha256"]
                or record.get("for") != "ppt" or record.get("rights", {}).get("ppt") is not True):
            raise ValueError("PPT 用途、许可或摘要不符")
    if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
        raise ValueError("字体在读取期间改变")
    with TTFont(io.BytesIO(raw), lazy=True) as f:
        os2 = f["OS/2"]
        cmap = f.getBestCmap()
        if any(c != "\n" and (not cmap.get(ord(c)) or not f.getGlyphID(cmap[ord(c)]))
               for c in set(text)):
            raise ValueError("字体缺字")
        if not editable:
            return face
        if raw[:4] != b"\x00\x01\x00\x00" or "glyf" not in f or "fvar" in f or f.flavor:
            raise ValueError("可编辑嵌入仅接受静态 TrueType 文件")
        if os2.fsType not in (0, 8):
            raise ValueError("fsType 不允许可编辑嵌入")
        names = [f["name"].getDebugName(i) or "" for i in (1, 2, 5, 4)]
        if not all(names):
            raise ValueError("字体缺少嵌入所需的名称")
        italic = os2.fsSelection & 1
        bold = bool(os2.fsSelection & 32 or os2.usWeightClass >= 700)
        slot = ("boldItalic" if bold else "italic") if italic else ("bold" if bold else "regular")
        # W3C EOT section 3.2. Keep the original sfnt, with no conversion or subsetting.
        ranges = [getattr(os2, f"ulUnicodeRange{i}") for i in range(1, 5)]
        pages = [getattr(os2, f"ulCodePageRange{i}", 0) for i in (1, 2)]
        header = bytearray(struct.pack("<4I10sBBIHH7I16x", 0, len(raw), 0x20001, 0,
                           f.getTableData("OS/2")[32:42], 1, italic, os2.usWeightClass,
                           os2.fsType, 0x504C, *ranges, *pages, f["head"].checkSumAdjustment))
        for s in [*names, ""]:
            encoded = s.encode("utf-16-le")
            header.extend(struct.pack("<HH", 0, len(encoded)) + encoded)
        struct.pack_into("<I", header, 0, len(header) + len(raw))
    return names[0], slot, bytes(header) + raw


def embed(prs, faces):
    if not faces:
        return
    from pptx.opc.constants import RELATIONSHIP_TYPE as RT
    from pptx.opc.packuri import PackURI
    from pptx.opc.package import Part
    from pptx.oxml.ns import qn
    from pptx.oxml.xmlchemy import OxmlElement
    top = prs._element
    top.set("embedTrueTypeFonts", "1")
    top.set("saveSubsetFonts", "0")
    fonts = OxmlElement("p:embeddedFontLst")
    top.insert_element_before(fonts, "p:custShowLst", "p:photoAlbum", "p:custDataLst",
                              "p:kinsoku", "p:defaultTextStyle", "p:modifyVerifier", "p:extLst")
    count = 0
    for family, variants in faces.items():
        group = OxmlElement("p:embeddedFont")
        desc = OxmlElement("p:font")
        desc.set("typeface", family)
        group.append(desc)
        for slot in ("regular", "bold", "italic", "boldItalic"):
            if slot not in variants:
                continue
            count += 1
            part = Part(PackURI(f"/ppt/fonts/font{count}.fntdata"), "application/x-fontdata",
                        prs.part.package, variants[slot])
            entry = OxmlElement("p:" + slot)
            entry.set(qn("r:id"), prs.part.relate_to(part, RT.FONT))
            group.append(entry)
        fonts.append(group)


def style(frame, font, size, color=None, space=0):
    """Set paragraph defaults as well as every run, including empty table cells."""
    from pptx.dml.color import RGBColor
    from pptx.oxml.ns import qn
    from pptx.oxml.xmlchemy import OxmlElement
    from pptx.util import Pt
    family, slot = font
    for para in frame.paragraphs:
        if space:
            para.space_after = Pt(space)
        for obj in [para, *para.runs]:
            f = obj.font
            f.name, f.size = family, Pt(size)
            f.bold, f.italic = slot in ("bold", "boldItalic"), slot in ("italic", "boldItalic")
            if color:
                f.color.rgb = RGBColor.from_string(color)
            for tag in ("a:ea", "a:cs"):
                node = f._rPr.find(qn(tag))
                if node is None:
                    node = OxmlElement(tag)
                    f._rPr.insert_element_before(node, "a:sym", "a:hlinkClick", "a:hlinkMouseOver", "a:extLst")
                node.set("typeface", family)
