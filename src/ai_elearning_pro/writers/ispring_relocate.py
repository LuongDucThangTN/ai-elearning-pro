"""Cập nhật đường dẫn dự án iSpring trong bản làm việc để nó tách khỏi thư mục gốc của người dùng.

iSpring ghi đường dẫn tuyệt đối của thư mục dự án vào tag cấp bài (ISPRING_RESOURCE_FOLDER,
ISPRING_PRESENTATION_PATH, ISPRING_SCREEN_RECS_UPDATED) và vào presentations2.xml. Bản làm việc
được sao chép sang chỗ khác nên phải trỏ các đường dẫn này về chỗ mới, đồng thời đổi ISPRING_UUID,
giống hệt thí nghiệm AUTO_TEST đã được người dùng xác nhận mở đúng trong iSpring 11.25.
"""
from __future__ import annotations

import logging
import uuid as uuidlib
from pathlib import Path, PureWindowsPath

from lxml import etree

from .ooxml_package import NS, NS_R, OoxmlPackage

log = logging.getLogger(__name__)

PATH_TAGS = ("ISPRING_RESOURCE_FOLDER", "ISPRING_SCREEN_RECS_UPDATED", "ISPRING_PRESENTATION_PATH")


def _win(p: Path) -> str:
    return str(PureWindowsPath(p))


def _presentation_tag_part(pkg: OoxmlPackage) -> str | None:
    root = pkg.xml("ppt/presentation.xml")
    rels = pkg.rels("ppt/presentation.xml")
    for t in root.findall("p:custDataLst/p:tags", NS):
        rid = t.get(f"{{{NS_R}}}id")
        if rid in rels:
            return rels[rid][1]
    return None


def needs_relocation(pptx: Path) -> bool:
    pkg = OoxmlPackage(pptx)
    part = _presentation_tag_part(pkg)
    if not part:
        return False
    tags = {t.get("name"): t.get("val") for t in pkg.xml(part).findall("p:tag", NS)}
    return tags.get("ISPRING_PRESENTATION_PATH", "").lower() != _win(pptx.resolve()).lower()


def relocate(pptx: Path, project_dir: Path | None) -> bool:
    """Trả về True nếu đã thay đổi. Không làm gì với file không có dữ liệu iSpring."""
    pkg = OoxmlPackage(pptx)
    part = _presentation_tag_part(pkg)
    if not part:
        return False
    root = pkg.xml(part)
    tags = {t.get("name"): t for t in root.findall("p:tag", NS)}
    if not any(k in tags for k in PATH_TAGS):
        return False
    new_uuid = "{" + str(uuidlib.uuid4()).upper() + "}"
    folder = _win(pptx.resolve().with_suffix("")) + "\\"
    values = {
        "ISPRING_RESOURCE_FOLDER": folder,
        "ISPRING_SCREEN_RECS_UPDATED": folder,
        "ISPRING_PRESENTATION_PATH": _win(pptx.resolve()),
        "ISPRING_UUID": new_uuid,
    }
    for k, v in values.items():
        if k in tags:
            tags[k].set("val", v)
        elif k in ("ISPRING_RESOURCE_FOLDER", "ISPRING_PRESENTATION_PATH"):
            etree.SubElement(root, f"{{{NS['p']}}}tag", name=k, val=v)
    pkg.set_xml(part, root)
    pkg.save()

    if project_dir and project_dir.is_dir():
        (project_dir / "uuid").write_text(new_uuid, encoding="utf-8")
        p2 = project_dir / "presentations2.xml"
        if p2.exists():
            x = etree.fromstring(p2.read_bytes())
            for pres in x.iterfind("presentation"):
                pres.set("src", _win(pptx.resolve()))
            p2.write_bytes(etree.tostring(x, xml_declaration=True, encoding="UTF-8"))
    log.info("Đã trỏ dữ liệu iSpring của bản làm việc về %s (UUID mới %s)", folder, new_uuid)
    return True
