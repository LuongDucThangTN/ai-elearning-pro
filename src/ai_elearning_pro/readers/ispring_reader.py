"""Đọc dữ liệu iSpring Suite lưu trong PPTX và thư mục dự án (chỉ đọc).

Định dạng đã xác minh thực tế với iSpring Suite 11.25 (báo cáo Giai đoạn 1-3):
- Tag lưu trong ppt/tags/tagN.xml, gắn qua <p:custDataLst><p:tags r:id/> của
  presentation.xml (cấp bài) và slideN.xml (cấp slide).
- Title trong Slide Properties  = tag cấp slide GENSWF_SLIDE_TITLE.
- Narration = tag cấp bài ISPRING_PRESENTATION_INFO_2 (<narration><audioTracks>/<videoTracks>),
  media trong <thư mục dự án>/audio2|video2/<resource>/info.xml.
"""
from __future__ import annotations

import posixpath
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from lxml import etree

from ..core.models import IspringPresentationInfo, IspringSlideInfo, NarrationTrack

NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}
R_ID = "{%s}id" % NS["r"]

TAG_SLIDE_TITLE = "GENSWF_SLIDE_TITLE"
TAG_SLIDE_ID = "ISPRING_SLIDE_ID_2"
TAG_ADVANCE = "GENSWF_ADVANCE_TIME"
TAG_INFO2 = "ISPRING_PRESENTATION_INFO_2"


def _rels(z: zipfile.ZipFile, part: str) -> dict[str, str]:
    d, f = posixpath.split(part)
    rels_name = posixpath.join(d, "_rels", f + ".rels")
    if rels_name not in z.namelist():
        return {}
    root = etree.fromstring(z.read(rels_name))
    out = {}
    for r in root.findall("rel:Relationship", NS):
        target = r.get("Target")
        if r.get("TargetMode") == "External":
            continue
        out[r.get("Id")] = posixpath.normpath(posixpath.join(d, target))
    return out


def _tags_of(z: zipfile.ZipFile, part: str, root) -> dict[str, str]:
    """Đọc toàn bộ tag gắn trực tiếp vào phần tử gốc (p:presentation / p:sld) của part."""
    rels = _rels(z, part)
    tags: dict[str, str] = {}
    # chỉ custDataLst cấp gốc (presentation) hoặc cSld (slide), không lấy tag của shape
    candidates = root.findall("p:custDataLst/p:tags", NS) + root.findall("p:cSld/p:custDataLst/p:tags", NS)
    for t in candidates:
        target = rels.get(t.get(R_ID))
        if not target or target not in z.namelist():
            continue
        troot = etree.fromstring(z.read(target))
        for tag in troot.findall("p:tag", NS):
            tags[tag.get("name")] = tag.get("val", "")
    return tags


def slide_parts_in_order(z: zipfile.ZipFile) -> list[tuple[int, str]]:
    """[(p:sldId/@id, 'ppt/slides/slideN.xml')] theo đúng thứ tự trình chiếu."""
    pres = etree.fromstring(z.read("ppt/presentation.xml"))
    rels = _rels(z, "ppt/presentation.xml")
    out = []
    for s in pres.findall("p:sldIdLst/p:sldId", NS):
        out.append((int(s.get("id")), rels[s.get(R_ID)]))
    return out


def parse_narration(info2_xml: str) -> list[NarrationTrack]:
    if not info2_xml.strip():
        return []
    root = etree.fromstring(info2_xml.encode("utf-8"))
    tracks = []
    for kind in ("audio", "video"):
        for t in root.iterfind(f"narration/{kind}Tracks/{kind}Track"):
            tracks.append(NarrationTrack(
                kind=kind,
                resource=t.get("resource", ""),
                slide_id=t.get("slideId", ""),
                duration_ms=int(float(t.get("duration", "0"))),
                start_ms=int(float(t.get("startTime", "0"))),
                name=t.get("name", ""),
                step_index=int(t.get("stepIndex", "0")),
                volume=float(t.get("volume", "1")),
                muted=t.get("muted", "false") == "true",
            ))
    return tracks


@dataclass
class IspringPptxData:
    presentation: IspringPresentationInfo
    slides: list[IspringSlideInfo] = field(default_factory=list)   # theo thứ tự slide


def read_ispring_from_pptx(pptx_path: Path) -> IspringPptxData:
    with zipfile.ZipFile(pptx_path) as z:
        pres_root = etree.fromstring(z.read("ppt/presentation.xml"))
        ptags = _tags_of(z, "ppt/presentation.xml", pres_root)
        info = IspringPresentationInfo(
            present=any(k.startswith(("ISPRING", "GENSWF")) for k in ptags),
            uuid=ptags.get("ISPRING_UUID"),
            project_version=ptags.get("ISPRING_PROJECT_VERSION"),
            resource_folder=ptags.get("ISPRING_RESOURCE_FOLDER"),
            course_title=ptags.get("ISPRING_PRESENTATION_COURSE_TITLE"),
            tracks=parse_narration(ptags.get(TAG_INFO2, "")),
            tags=ptags,
        )
        slides = []
        for _sid, part in slide_parts_in_order(z):
            sroot = etree.fromstring(z.read(part))
            st = _tags_of(z, part, sroot)
            adv = st.get(TAG_ADVANCE)
            slides.append(IspringSlideInfo(
                slide_id=st.get(TAG_SLIDE_ID),
                title=st.get(TAG_SLIDE_TITLE),
                advance_time=float(adv) if adv else None,
                tags=st,
            ))
            if any(k.startswith(("ISPRING", "GENSWF")) for k in st):
                info.present = True
    return IspringPptxData(presentation=info, slides=slides)


# ---------------- thư mục dự án iSpring ----------------

@dataclass
class MediaClipInfo:
    kind: str
    resource: str
    files: list[Path]
    duration_ms: int
    exists: bool


def find_project_dir(pptx_path: Path) -> Path | None:
    """iSpring đặt thư mục dự án cạnh PPTX, cùng tên (không có đuôi)."""
    d = pptx_path.with_suffix("")
    return d if d.is_dir() else None


def read_media_clip(project_dir: Path, kind: str, resource: str) -> MediaClipInfo:
    folder = project_dir / f"{kind}2" / resource
    info = folder / "info.xml"
    if not info.exists():
        return MediaClipInfo(kind, resource, [], 0, False)
    root = etree.fromstring(info.read_bytes())
    files = [(folder / f.get("path").replace("\\", "/")).resolve() for f in root.iterfind("files/file")]
    dur = sum(int(float(r.get("duration", "0"))) for r in root.iterfind("dataChunks/fileChunk/range"))
    return MediaClipInfo(kind, resource, files, dur, all(p.exists() for p in files))


def read_presentations2(project_dir: Path) -> list[str]:
    p = project_dir / "presentations2.xml"
    if not p.exists():
        return []
    root = etree.fromstring(p.read_bytes())
    return [r.get("src") for r in root.iterfind("presentation/resource")]
