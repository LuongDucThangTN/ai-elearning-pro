from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QPlainTextEdit

from ...infra.logging_setup import add_ui_listener


class _Bridge(QObject):
    line = Signal(str)


class LogPanel(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMaximumBlockCount(2000)
        self.setPlaceholderText("Nhật ký thao tác")
        self._bridge = _Bridge()
        self._bridge.line.connect(self.appendPlainText)
        fmt = logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%H:%M:%S")
        add_ui_listener(lambda rec: self._bridge.line.emit(fmt.format(rec)))
