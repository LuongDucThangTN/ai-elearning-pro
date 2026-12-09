from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QVBoxLayout, QWidget

from ...core.models import SlideContent


class SlidePreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.image = QLabel("Chọn một slide để xem")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumHeight(240)
        self.image.setStyleSheet("background:#f3f4f6;border:1px solid #d1d5db;border-radius:6px;")
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        lay = QVBoxLayout(self)
        lay.addWidget(self.image, 3)
        lay.addWidget(self.details, 2)
        self._pix: QPixmap | None = None

    def show_slide(self, slide: SlideContent, preview: Path | None) -> None:
        if preview and preview.exists():
            self._pix = QPixmap(str(preview))
            self._rescale()
        else:
            self._pix = None
            self.image.setText(f"Slide {slide.index}\n(chưa có ảnh xem trước)")
        isp = slide.ispring
        lines = [
            f"Slide {slide.index}   (layout: {slide.layout_name}{', ẩn' if slide.hidden else ''})",
            f"Tiêu đề PowerPoint: {slide.title_placeholder or '— không có placeholder tiêu đề —'}",
            f"Title iSpring (Slide Properties): {isp.title or '— chưa đặt (iSpring dùng tiêu đề PowerPoint) —'}",
            f"ID slide iSpring: {isp.slide_id or '—'}",
            f"Ảnh: {slide.picture_count}  Bảng: {len(slide.tables)}  Biểu đồ: {len(slide.chart_titles)}"
            f"  SmartArt: {'có' if slide.has_smartart else 'không'}  Media trên slide: {slide.media_count}",
            "",
            "— Nội dung —",
            slide.plain_text or "(không có chữ)",
            "",
            "— Speaker Notes —",
            slide.notes or "(trống)",
        ]
        self.details.setPlainText("\n".join(lines))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()

    def _rescale(self):
        if self._pix:
            self.image.setPixmap(self._pix.scaled(self.image.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
