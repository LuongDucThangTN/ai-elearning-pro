"""Trang "Tạo Title iSpring": AI đề xuất → người dùng duyệt/sửa → ghi vào Slide Properties."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ...core.status import Status
from ...services.title_service import TitleRow

COLS = ["Ghi", "Slide", "Tiêu đề PowerPoint", "Title iSpring hiện tại", "Title đề xuất (sửa được)",
        "Tin cậy", "Trạng thái", "Lý do"]
C_CHECK, C_IDX, C_PPT, C_CUR, C_NEW, C_CONF, C_STATUS, C_REASON = range(8)


class TitlePage(QWidget):
    propose_requested = Signal(str)          # nguồn: local | heuristic
    write_requested = Signal(list)           # list[TitleRow]
    title_edited = Signal(int, str)          # proposal_id, title
    auto_requested = Signal(str, bool, bool)  # nguồn, điền cả dòng cần kiểm tra, ghi đè Title có sẵn

    def __init__(self, parent=None):
        super().__init__(parent)
        self.info = QLabel("<b>⚡ Tự động điền Title</b>: AI đặt Title cho mọi slide, tự ghi vào Slide Properties iSpring "
                           "và xuất file mới cạnh file gốc. Hoặc duyệt từng dòng bên dưới rồi bấm Ghi.")
        self.info.setWordWrap(True)
        self.source = QComboBox()
        self.source.addItem("AI trên máy (LM Studio, miễn phí)", "local")
        self.source.addItem("Gợi ý cơ bản (không dùng AI)", "heuristic")
        self.btn_propose = QPushButton("AI đề xuất Title")
        self.btn_select = QPushButton("Chọn các dòng đủ tin cậy")
        self.btn_write = QPushButton("Ghi Title đã chọn vào iSpring")
        self.btn_write.setStyleSheet("font-weight:bold;")
        self.btn_auto = QPushButton("⚡ Tự động điền Title")
        self.btn_auto.setStyleSheet("font-weight:bold; padding:6px 14px; background:#2563eb; color:white;")
        self.chk_review = QCheckBox("Điền cả slide AI chưa chắc chắn")
        self.chk_overwrite = QCheckBox("Ghi đè Title iSpring đã có")
        # mặc định đặt lại toàn bộ Title (yêu cầu của người dùng)
        self.chk_review.setChecked(True)
        self.chk_overwrite.setChecked(True)
        auto_bar = QHBoxLayout()
        for w in (self.btn_auto, self.chk_review, self.chk_overwrite):
            auto_bar.addWidget(w)
        auto_bar.addStretch()
        bar = QHBoxLayout()
        bar.addWidget(self.source)
        for b in (self.btn_propose, self.btn_select, self.btn_write):
            bar.addWidget(b)
        bar.addStretch()

        self.table = QTableWidget(0, len(COLS))
        self.table.setHorizontalHeaderLabels(COLS)
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemChanged.connect(self._on_item_changed)

        lay = QVBoxLayout(self)
        lay.addWidget(self.info)
        lay.addLayout(auto_bar)
        lay.addLayout(bar)
        lay.addWidget(self.table, 1)

        self.btn_auto.clicked.connect(lambda: self.auto_requested.emit(
            self.source.currentData(), self.chk_review.isChecked(), self.chk_overwrite.isChecked()))
        self.btn_propose.clicked.connect(lambda: self.propose_requested.emit(self.source.currentData()))
        self.btn_select.clicked.connect(self.select_confident)
        self.btn_write.clicked.connect(lambda: self.write_requested.emit(self.checked_rows()))
        self.rows: list[TitleRow] = []
        self.threshold = 0.75
        self._loading = False

    def show_rows(self, rows: list[TitleRow], threshold: float) -> None:
        self._loading = True
        self.rows, self.threshold = rows, threshold
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            chk.setCheckState(Qt.Unchecked)
            self.table.setItem(r, C_CHECK, chk)
            vals = {C_IDX: str(row.index), C_PPT: row.ppt_title or "—", C_CUR: row.current or "(mặc định)",
                    C_CONF: f"{row.confidence:.0%}", C_STATUS: row.status.label, C_REASON: row.reason}
            for c, v in vals.items():
                it = QTableWidgetItem(v)
                it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                self.table.setItem(r, c, it)
            new = QTableWidgetItem(row.title)
            new.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsEditable)
            self.table.setItem(r, C_NEW, new)
            color = None
            if row.status == Status.NEEDS_REVIEW:
                color = QColor("#fff4ce")
            elif row.status == Status.WRITTEN:
                color = QColor("#dff6dd")
            elif row.status == Status.ERROR:
                color = QColor("#fde7e9")
            if color:
                for c in range(len(COLS)):
                    self.table.item(r, c).setBackground(color)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(C_NEW, 320)
        self._loading = False

    def select_confident(self) -> None:
        """Chỉ tự chọn dòng đủ tin cậy và KHÔNG ghi đè Title iSpring đã có khác với đề xuất."""
        for r, row in enumerate(self.rows):
            ok = (row.confidence >= self.threshold and row.status in (Status.PROPOSED, Status.CONFIRMED)
                  and (not row.current or row.current == row.title))
            self.table.item(r, C_CHECK).setCheckState(Qt.Checked if ok else Qt.Unchecked)

    def checked_rows(self) -> list[TitleRow]:
        out = []
        for r, row in enumerate(self.rows):
            if self.table.item(r, C_CHECK).checkState() == Qt.Checked:
                row.title = self.table.item(r, C_NEW).text().strip()
                out.append(row)
        return out

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or item.column() != C_NEW:
            return
        row = self.rows[item.row()]
        if item.text().strip() != row.title:
            row.title = item.text().strip()
            row.status = Status.CONFIRMED
            self.title_edited.emit(row.proposal_id, row.title)
            self.table.item(item.row(), C_STATUS).setText(Status.CONFIRMED.label)
            self.table.item(item.row(), C_CHECK).setCheckState(Qt.Checked)   # sửa tay = xác nhận
