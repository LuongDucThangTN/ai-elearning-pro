"""Ghi Title vào Slide Properties của iSpring Suite.

Cơ chế đã xác minh thực tế với iSpring Suite 11.25 (báo cáo Giai đoạn 1–3):
Title = tag cấp slide GENSWF_SLIDE_TITLE trong ppt/tags/tagN.xml, gắn qua
<p:cSld><p:custDataLst><p:tags r:id/></p:custDataLst>. Không có tag = iSpring dùng tiêu đề PowerPoint.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from lxml import etree

from ..readers.ispring_reader import TAG_SLIDE_TITLE, read_ispring_from_pptx, slide_parts_in_order
from .ooxml_package import CT_TAGS, NS, NS_P, NS_R, REL_TAGS, OoxmlPackage

log = logging.getLogger(__name__)
MAX_TITLE_LEN = 200


class TitleWriteError(Exception):
    pass


@dataclass
class TitleWriteResult:
    written: dict[int, str]          # slide index -> title đã ghi ("" = đã xóa, trở về mặc định)
    verified: bool
    mismatches: dict[int, tuple[str | None, str | None]]


def _slide_tag_part(pkg: OoxmlPackage, slide_part: str, create: bool) -> str | None:
    root = pkg.xml(slide_part)
    csld = root.find("p:cSld", NS)
    rels = pkg.rels(slide_part)
    for t in csld.findall("p:custDataLst/p:tags", NS):
        rid = t.get(f"{{{NS_R}}}id")
        if rid in rels and rels[rid][1] in pkg.parts:
            return rels[rid][1]
    if not create:
        return None
    tag_part = pkg.new_part_name("ppt/tags/tag{}.xml")
    tag_root = etree.Element(f"{{{NS_P}}}tagLst", nsmap={"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
                                                          "r": NS_R, "p": NS_P})
    pkg.set_xml(tag_part, tag_root)
    pkg.add_override(tag_part, CT_TAGS)
    rid = pkg.add_rel(slide_part, REL_TAGS, tag_part)
    cdl = csld.find("p:custDataLst", NS)
    if cdl is None:
        cdl = etree.Element(f"{{{NS_P}}}custDataLst")
        # thứ tự trong cSld: bg?, spTree, custDataLst?, controls?, extLst?
        sptree = csld.find("p:spTree", NS)
        sptree.addnext(cdl)
    etree.SubElement(cdl, f"{{{NS_P}}}tags").set(f"{{{NS_R}}}id", rid)
    pkg.set_xml(slide_part, root)
    return tag_part


def _set_tag(pkg: OoxmlPackage, tag_part: str, name: str, value: str | None) -> None:
    root = pkg.xml(tag_part)
    existing = [t for t in root.findall("p:tag", NS) if t.get("name") == name]
    if value is None:
        for t in existing:
            root.remove(t)
    elif existing:
        existing[0].set("val", value)
        for t in existing[1:]:
            root.remove(t)
    else:
        # iSpring đặt GENSWF_SLIDE_TITLE lên đầu danh sách tag
        el = etree.Element(f"{{{NS_P}}}tag", name=name, val=value)
        root.insert(0, el)
    pkg.set_xml(tag_part, root)


def clean_title(title: str) -> str:
    t = " ".join(title.replace("\r", " ").replace("\n", " ").split())
    if len(t) > MAX_TITLE_LEN:
        raise TitleWriteError(f"Title quá dài ({len(t)} ký tự): {t[:40]}…")
    return t


def write_titles(pptx: Path, titles: dict[int, str | None]) -> TitleWriteResult:
    """Ghi Title cho các slide (chỉ số 1-based). None hoặc "" = xóa tag (dùng lại tiêu đề PowerPoint).

    Ghi đè trực tiếp lên `pptx` (là bản làm việc; người gọi phải sao lưu trước), rồi đọc lại để kiểm chứng.
    """
    pkg = OoxmlPackage(pptx)
    import zipfile
    with zipfile.ZipFile(pptx) as z:
        slide_parts = [p for _id, p in slide_parts_in_order(z)]
    planned: dict[int, str] = {}
    for idx, title in titles.items():
        if not 1 <= idx <= len(slide_parts):
            raise TitleWriteError(f"Slide {idx} không tồn tại (bài có {len(slide_parts)} slide)")
        value = clean_title(title) if title else ""
        part = _slide_tag_part(pkg, slide_parts[idx - 1], create=bool(value))
        if part is None:            # xóa title nhưng slide chưa có tag: không cần làm gì
            planned[idx] = ""
            continue
        _set_tag(pkg, part, TAG_SLIDE_TITLE, value or None)
        planned[idx] = value
    pkg.save()
    log.info("Đã ghi %d Title iSpring vào %s", len(planned), pptx.name)

    # kiểm chứng: đọc lại từ file trên đĩa
    after = read_ispring_from_pptx(pptx).slides
    mismatches = {}
    for idx, want in planned.items():
        got = after[idx - 1].title
        if (got or "") != want:
            mismatches[idx] = (want, got)
    if mismatches:
        log.error("Kiểm chứng Title thất bại: %s", mismatches)
    return TitleWriteResult(written=planned, verified=not mismatches, mismatches=mismatches)
