"""Logging: file JSON-lines + console + bộ nhận cho giao diện."""
from __future__ import annotations

import json
import logging
import logging.handlers
from datetime import datetime
from pathlib import Path
from typing import Callable

_ui_listeners: list[Callable[[logging.LogRecord], None]] = []


class JsonLineFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        d = {
            "time": datetime.fromtimestamp(record.created).isoformat(timespec="seconds"),
            "level": record.levelname,
            "module": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d, ensure_ascii=False)


class _UiHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        for fn in list(_ui_listeners):
            try:
                fn(record)
            except Exception:  # không để lỗi UI làm hỏng logging
                pass


def add_ui_listener(fn: Callable[[logging.LogRecord], None]) -> None:
    _ui_listeners.append(fn)


def setup_logging(log_dir: Path, level: int = logging.INFO) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "app.jsonl"
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        root.removeHandler(h)
    fh = logging.handlers.RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    fh.setFormatter(JsonLineFormatter())
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(fh)
    root.addHandler(ch)
    root.addHandler(_UiHandler())
    return log_file
