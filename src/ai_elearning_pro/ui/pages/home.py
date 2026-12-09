from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QVBoxLayout, QWidget)

from ...infra.environment import EnvironmentInfo


class HomePage(QWidget):
    new_project = Signal(Path)
    open_project = Signal(Path)
    quick_auto = Signal(Path)

    def __init__(self, parent=None):
        super().__init__(parent)
        title = QLabel("<h1>AI E-LEARNING PRO</h1><p>Phân tích PowerPoint, tạo Title iSpring, Speaker Notes và đồng bộ Narration.</p>")
        btn_auto = QPushButton("⚡ Tự động điền Title cho file PowerPoint…")
        btn_auto.setStyleSheet("font-weight:bold; padding:6px 14px; background:#2563eb; color:white;")
        btn_auto.clicked.connect(self._pick_auto)
        btn_new = QPushButton("Tạo dự án mới từ file PowerPoint…")
        btn_open = QPushButton("Mở dự án…")
        btn_new.clicked.connect(self._pick_pptx)
        btn_open.clicked.connect(self._pick_dir)
        row = QHBoxLayout()
        row.addWidget(btn_auto)
        row.addWidget(btn_new)
        row.addWidget(btn_open)
        row.addStretch()

        self.env_box = QGroupBox("Môi trường")
        self.env_form = QFormLayout(self.env_box)

        self.recent = QListWidget()
        self.recent.itemDoubleClicked.connect(lambda it: self.open_project.emit(Path(it.data(256))))
        recent_box = QGroupBox("Dự án gần đây (nhấp đúp để mở)")
        QVBoxLayout(recent_box).addWidget(self.recent)

        lay = QVBoxLayout(self)
        lay.addWidget(title)
        lay.addLayout(row)
        lay.addWidget(self.env_box)
        lay.addWidget(recent_box, 1)

    def set_environment(self, env: EnvironmentInfo) -> None:
        while self.env_form.rowCount():
            self.env_form.removeRow(0)
        isp = f"{env.ispring_name} {env.ispring_version}" if env.ispring_version else "Không tìm thấy"
        support = ("✅ đã kiểm chứng ghi Title/Narration" if env.ispring_write_supported
                   else "⚠️ chưa kiểm chứng: chỉ đọc, không ghi iSpring")
        self.env_form.addRow("iSpring Suite:", QLabel(f"{isp}  —  {support}"))
        self.env_form.addRow("PowerPoint:", QLabel(env.powerpoint_version or "Không xác định"))
        self.env_form.addRow("FFmpeg:", QLabel(env.ffmpeg or "Không tìm thấy trong PATH"))

    def set_recent(self, paths: list[Path]) -> None:
        self.recent.clear()
        for p in paths:
            it = QListWidgetItem(f"{p.name}    ({p})")
            it.setData(256, str(p))
            self.recent.addItem(it)

    def _pick_pptx(self):
        f, _ = QFileDialog.getOpenFileName(self, "Chọn file PowerPoint", "", "PowerPoint (*.pptx)")
        if f:
            self.new_project.emit(Path(f))

    def _pick_auto(self):
        f, _ = QFileDialog.getOpenFileName(self, "Chọn file PowerPoint cần điền Title", "", "PowerPoint (*.pptx)")
        if f:
            self.quick_auto.emit(Path(f))

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục dự án")
        if d:
            self.open_project.emit(Path(d))
