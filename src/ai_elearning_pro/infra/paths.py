"""Đường dẫn chuẩn của ứng dụng."""
from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "AI_ELEARNING_PRO"


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    p = Path(base) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def default_workspace() -> Path:
    p = Path.home() / "Documents" / "AI_ELEARNING_PRO_Projects"
    return p
