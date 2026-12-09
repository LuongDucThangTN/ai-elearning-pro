"""Chuẩn bị dữ liệu slide cho AI: nội dung từng slide + ngữ cảnh toàn bài."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..core.models import PresentationContent, SlideContent

MAX_TEXT_CHARS = 1500
MAX_NOTES_CHARS = 800
LOW_TEXT_CHARS = 40   # ít chữ hơn ngưỡng này: nên gửi kèm ảnh slide để AI "nhìn"


@dataclass
class SlideBrief:
    index: int
    ppt_title: str | None
    current_ispring_title: str | None
    text: str
    notes: str
    pictures: int
    tables: int
    charts: int
    smartart: bool
    hidden: bool
    preview: Path | None = None
    narration: str = ""          # ví dụ "video narration 35s" (iSpring)

    @property
    def low_text(self) -> bool:
        return len(self.text.strip()) < LOW_TEXT_CHARS

    def as_prompt_block(self) -> str:
        lines = [f"### Slide {self.index}" + (" (ẩn)" if self.hidden else "")]
        if self.ppt_title:
            lines.append(f"Tiêu đề trên slide: {self.ppt_title}")
        if self.text:
            lines.append("Nội dung:\n" + self.text)
        extras = []
        if self.pictures:
            extras.append(f"{self.pictures} ảnh")
        if self.tables:
            extras.append(f"{self.tables} bảng")
        if self.charts:
            extras.append(f"{self.charts} biểu đồ")
        if self.smartart:
            extras.append("SmartArt")
        if extras:
            lines.append("Thành phần trực quan: " + ", ".join(extras))
        if self.narration:
            lines.append("Narration iSpring: " + self.narration)
        if self.notes:
            lines.append("Speaker Notes:\n" + self.notes)
        return "\n".join(lines)


def _clip(s: str, n: int) -> str:
    s = s.strip()
    return s if len(s) <= n else s[:n] + " …"


def brief(slide: SlideContent, previews_dir: Path | None = None) -> SlideBrief:
    p = previews_dir / f"slide_{slide.index:03d}.png" if previews_dir else None
    return SlideBrief(
        index=slide.index,
        ppt_title=slide.title_placeholder,
        current_ispring_title=slide.ispring.title,
        text=_clip(slide.plain_text, MAX_TEXT_CHARS),
        notes=_clip(slide.notes or "", MAX_NOTES_CHARS),
        pictures=slide.picture_count,
        tables=len(slide.tables),
        charts=len(slide.chart_titles),
        smartart=slide.has_smartart,
        hidden=slide.hidden,
        preview=p if p and p.exists() else None,
    )


def brief_deck(content: PresentationContent, previews_dir: Path | None = None) -> list[SlideBrief]:
    out = [brief(s, previews_dir) for s in content.slides]
    by_slide: dict[str, list[str]] = {}
    for t in content.ispring.tracks:
        by_slide.setdefault(t.slide_id, []).append(f"{t.kind} {t.duration_ms / 1000:.0f}s ({t.name})")
    for b, s in zip(out, content.slides):
        b.narration = ", ".join(by_slide.get(s.ispring.slide_id or "", []))
    return out
