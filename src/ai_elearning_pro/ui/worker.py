"""Chạy tác vụ nặng ở luồng nền để giao diện không bị treo."""
from __future__ import annotations

import logging
import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, Signal

log = logging.getLogger(__name__)


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class Job(QRunnable):
    def __init__(self, fn: Callable[..., Any], *args, **kwargs):
        super().__init__()
        self.fn, self.args, self.kwargs = fn, args, kwargs
        self.signals = _Signals()

    def run(self) -> None:
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as e:  # báo lỗi về giao diện
            log.error("Tác vụ lỗi: %s\n%s", e, traceback.format_exc())
            self.signals.failed.emit(str(e))
        else:
            self.signals.done.emit(result)
