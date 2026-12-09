"""Sửa gói OOXML (PPTX) ở mức file zip: đọc hết vào bộ nhớ, sửa part, ghi ra file tạm rồi thay thế.

Giữ nguyên thứ tự và nội dung các part không bị sửa (byte-for-byte).
"""
from __future__ import annotations

import os
import posixpath
import re
import tempfile
import zipfile
from pathlib import Path

from lxml import etree

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS_CT = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_TAGS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/tags"
CT_TAGS = "application/vnd.openxmlformats-officedocument.presentationml.tags+xml"
NS = {"p": NS_P, "r": NS_R, "rel": NS_PKG_REL, "ct": NS_CT}


class OoxmlPackage:
    def __init__(self, path: Path):
        self.path = path
        with zipfile.ZipFile(path) as z:
            self.infos = z.infolist()
            self.parts: dict[str, bytes] = {i.filename: z.read(i.filename) for i in self.infos}
        self.order = [i.filename for i in self.infos]
        self.changed: set[str] = set()

    # ---------- truy cập part ----------
    def xml(self, name: str):
        return etree.fromstring(self.parts[name])

    def set_xml(self, name: str, root) -> None:
        self.parts[name] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
        if name not in self.order:
            self.order.append(name)
        self.changed.add(name)

    @staticmethod
    def rels_name(part: str) -> str:
        d, f = posixpath.split(part)
        return posixpath.join(d, "_rels", f + ".rels")

    def rels(self, part: str) -> dict[str, tuple[str, str]]:
        """rId -> (type, đường dẫn part tuyệt đối trong gói)."""
        rn = self.rels_name(part)
        if rn not in self.parts:
            return {}
        d = posixpath.dirname(part)
        out = {}
        for r in self.xml(rn).findall("rel:Relationship", NS):
            if r.get("TargetMode") == "External":
                continue
            out[r.get("Id")] = (r.get("Type"), posixpath.normpath(posixpath.join(d, r.get("Target"))))
        return out

    def add_rel(self, part: str, rel_type: str, target_part: str) -> str:
        rn = self.rels_name(part)
        if rn in self.parts:
            root = self.xml(rn)
        else:
            root = etree.Element(f"{{{NS_PKG_REL}}}Relationships", nsmap={None: NS_PKG_REL})
        used = {r.get("Id") for r in root}
        n = 1
        while f"rId{n}" in used:
            n += 1
        rid = f"rId{n}"
        target = posixpath.relpath(target_part, posixpath.dirname(part))
        etree.SubElement(root, f"{{{NS_PKG_REL}}}Relationship", Id=rid, Type=rel_type, Target=target)
        self.set_xml(rn, root)
        return rid

    def add_override(self, part: str, content_type: str) -> None:
        ct = self.xml("[Content_Types].xml")
        pn = "/" + part
        if not any(o.get("PartName") == pn for o in ct.findall("ct:Override", NS)):
            etree.SubElement(ct, f"{{{NS_CT}}}Override", PartName=pn, ContentType=content_type)
            self.set_xml("[Content_Types].xml", ct)

    def new_part_name(self, pattern: str) -> str:
        """pattern dạng 'ppt/tags/tag{}.xml' -> tên chưa dùng."""
        rx = re.compile(re.escape(pattern).replace(r"\{\}", r"(\d+)"))
        nums = [int(m.group(1)) for n in self.parts if (m := rx.fullmatch(n))]
        return pattern.format(max(nums, default=0) + 1)

    # ---------- ghi ----------
    def save(self, out: Path | None = None) -> Path:
        out = out or self.path
        fd, tmp = tempfile.mkstemp(suffix=".pptx", dir=str(out.parent))
        os.close(fd)
        try:
            info_by_name = {i.filename: i for i in self.infos}
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
                for name in self.order:
                    data = self.parts[name]
                    old = info_by_name.get(name)
                    if old is not None and name not in self.changed:
                        z.writestr(old, data, compress_type=old.compress_type)
                    else:
                        z.writestr(name, data)
            with zipfile.ZipFile(tmp) as z:   # tự kiểm tra trước khi thay thế
                if z.testzip() is not None:
                    raise IOError("File zip vừa ghi bị hỏng")
            os.replace(tmp, out)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
        return out
