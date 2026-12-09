"""Đọc nội dung PowerPoint (chỉ đọc): văn bản, bảng, biểu đồ, SmartArt, ảnh, notes + dữ liệu iSpring."""
from __future__ import annotations

import logging
from pathlib import Path

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE, PP_PLACEHOLDER
from pptx.shapes.group import GroupShape

from ..core.models import PresentationContent, SlideContent, TableData
from .ispring_reader import read_ispring_from_pptx

log = logging.getLogger(__name__)

_TITLE_TYPES = {PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE}
_SMARTART_URI = "http://schemas.openxmlformats.org/drawingml/2006/diagram"


def _iter_shapes(shapes):
    for sh in shapes:
        if isinstance(sh, GroupShape):
            yield from _iter_shapes(sh.shapes)
        else:
            yield sh


def _is_title(sh) -> bool:
    try:
        return sh.is_placeholder and sh.placeholder_format.type in _TITLE_TYPES
    except (ValueError, AttributeError):
        return False


def _paragraphs(tf) -> list[str]:
    return [p.text.strip() for p in tf.paragraphs if p.text.strip()]


def read_presentation(path: Path) -> PresentationContent:
    prs = Presentation(str(path))
    isp = read_ispring_from_pptx(path)
    slides: list[SlideContent] = []
    for i, slide in enumerate(prs.slides, start=1):
        sc = SlideContent(
            index=i,
            ppt_slide_id=slide.slide_id,
            layout_name=slide.slide_layout.name,
            title_placeholder=None,
            hidden=slide._element.get("show") == "0",
        )
        for sh in _iter_shapes(slide.shapes):
            if _is_title(sh) and sh.has_text_frame:
                t = " ".join(_paragraphs(sh.text_frame))
                sc.title_placeholder = t or None
                continue
            if sh.has_text_frame:
                sc.texts.extend(_paragraphs(sh.text_frame))
            if getattr(sh, "has_table", False) and sh.has_table:
                rows = [[c.text.strip() for c in r.cells] for r in sh.table.rows]
                sc.tables.append(TableData(rows))
            if getattr(sh, "has_chart", False) and sh.has_chart:
                ch = sh.chart
                if ch.has_title and ch.chart_title.has_text_frame:
                    sc.chart_titles.append(ch.chart_title.text_frame.text.strip())
            if sh.shape_type == MSO_SHAPE_TYPE.PICTURE:
                sc.picture_count += 1
            if sh.shape_type == MSO_SHAPE_TYPE.MEDIA:
                sc.media_count += 1
            gd = sh._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}graphicData")
            if gd is not None and gd.get("uri") == _SMARTART_URI:
                sc.has_smartart = True
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            sc.notes = slide.notes_slide.notes_text_frame.text
        if i - 1 < len(isp.slides):
            sc.ispring = isp.slides[i - 1]
        slides.append(sc)
    log.info("Đã đọc %s: %d slide, iSpring=%s, %d track narration",
             path.name, len(slides), isp.presentation.present, len(isp.presentation.tracks))
    return PresentationContent(
        path=path,
        slide_width=prs.slide_width,
        slide_height=prs.slide_height,
        slides=slides,
        ispring=isp.presentation,
    )
