from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...core.models import PresentationContent
from ..widgets.slide_preview import SlidePreview

COLS = ["Slide", "Tiêu đề PowerPoint", "Title iSpring", "Audio", "Video", "Notes"]


class ProjectPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.header = QLabel("<i>Chưa mở dự án</i>")
        self.btn_rescan = QPushButton("Quét lại PowerPoint")
        self.btn_previews = QPushButton("Tạo ảnh xem trước (PowerPoint)")
        self.btn_folder = QPushButton("Mở thư mục dự án")
        top = QHBoxLayout()
        top.addWidget(self.header, 1)
        for b in (self.btn_rescan, self.btn_previews, self.btn_folder):
            top.addWidget(b)

        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        hh.setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._on_select)

        self.preview = SlidePreview()
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.table)
        split.addWidget(self.preview)
        split.setSizes([700, 500])

        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(split, 1)
        self.content: PresentationContent | None = None
        self.previews_dir: Path | None = None

    def show_content(self, title: str, content: PresentationContent, previews_dir: Path) -> None:
        self.content, self.previews_dir = content, previews_dir
        isp = content.ispring
        self.header.setText(
            f"<b>{title}</b> — {len(content.slides)} slide — "
            + (f"dữ liệu iSpring: có (project {isp.project_version}), {len(isp.tracks)} track narration"
               if isp.present else "chưa có dữ liệu iSpring"))
        by_slide: dict[str, dict[str, list]] = {}
        for t in isp.tracks:
            by_slide.setdefault(t.slide_id, {"audio": [], "video": []})[t.kind].append(t)
        self.table.setRowCount(len(content.slides))
        for r, s in enumerate(content.slides):
            tr = by_slide.get(s.ispring.slide_id or "", {"audio": [], "video": []})
            fmt = lambda lst: ", ".join(f"{x.name or x.resource} ({x.duration_ms/1000:.1f}s)" for x in lst)
            vals = [str(s.index), s.title_placeholder or "—", s.ispring.title or "",
                    fmt(tr["audio"]), fmt(tr["video"]), (s.notes or "").replace("\n", " ")[:120]]
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 2 and not v:
                    it.setText("(mặc định)")
                    it.setForeground(Qt.gray)
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        if content.slides:
            self.table.selectRow(0)

    def _on_select(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows or not self.content:
            return
        s = self.content.slides[rows[0].row()]
        p = self.previews_dir / f"slide_{s.index:03d}.png" if self.previews_dir else None
        self.preview.show_slide(s, p)
