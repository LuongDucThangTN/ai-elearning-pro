"""Mô hình dữ liệu dùng chung giữa các mô-đun."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class NarrationTrack:
    """Một track trong <narration> của ISPRING_PRESENTATION_INFO_2."""
    kind: str               # "audio" | "video"
    resource: str           # tên thư mục audio2/<id> hoặc video2/<id>
    slide_id: str           # ISPRING_SLIDE_ID_2 của slide
    duration_ms: int
    start_ms: int = 0
    name: str = ""
    step_index: int = 0
    volume: float = 1.0
    muted: bool = False


@dataclass
class IspringSlideInfo:
    slide_id: str | None = None          # ISPRING_SLIDE_ID_2
    title: str | None = None             # GENSWF_SLIDE_TITLE (Title trong Slide Properties)
    advance_time: float | None = None    # GENSWF_ADVANCE_TIME (giây)
    tags: dict[str, str] = field(default_factory=dict)


@dataclass
class TableData:
    rows: list[list[str]]


@dataclass
class SlideContent:
    index: int                           # 1-based
    ppt_slide_id: int                    # p:sldId/@id
    layout_name: str
    title_placeholder: str | None        # chữ trong placeholder tiêu đề PowerPoint
    texts: list[str] = field(default_factory=list)       # đoạn văn (gồm gạch đầu dòng)
    tables: list[TableData] = field(default_factory=list)
    chart_titles: list[str] = field(default_factory=list)
    has_smartart: bool = False
    picture_count: int = 0
    media_count: int = 0                 # audio/video nhúng trong slide PowerPoint
    notes: str = ""
    hidden: bool = False
    ispring: IspringSlideInfo = field(default_factory=IspringSlideInfo)

    @property
    def plain_text(self) -> str:
        parts = list(self.texts)
        for t in self.tables:
            parts.extend(" | ".join(r) for r in t.rows)
        parts.extend(self.chart_titles)
        return "\n".join(p for p in parts if p.strip())


@dataclass
class IspringPresentationInfo:
    present: bool = False                # file có dữ liệu iSpring không
    uuid: str | None = None
    project_version: str | None = None
    resource_folder: str | None = None   # đường dẫn ghi trong tag (có thể là máy khác)
    course_title: str | None = None
    tracks: list[NarrationTrack] = field(default_factory=list)
    tags: dict[str, str] = field(default_factory=dict)


@dataclass
class PresentationContent:
    path: Path
    slide_width: int
    slide_height: int
    slides: list[SlideContent]
    ispring: IspringPresentationInfo

    def slide_by_ispring_id(self, sid: str) -> SlideContent | None:
        return next((s for s in self.slides if s.ispring.slide_id == sid), None)
