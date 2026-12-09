"""Đường dẫn chuẩn của ứng dụng."""
from __future__ import annotations

import logging
import os
from pathlib import Path

APP_NAME = "AI_ELEARNING_PRO"
log = logging.getLogger(__name__)


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    p = Path(base) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def ensure_writable_dir(p: Path) -> bool:
    try:
        p.mkdir(parents=True, exist_ok=True)
        probe = p / ".aiep_write_test"
        probe.write_text("ok")
        probe.unlink()
        return True
    except OSError as e:
        log.warning("Không dùng được thư mục %s: %s", p, e)
        return False


def default_workspace() -> Path:
    r"""Chọn thư mục chứa dự án.

    Không dùng Documents/Desktop/Pictures...: trên máy có bật Windows Defender
    "Controlled folder access", Python bị chặn ghi vào đó (đã xác minh: sự kiện Defender 1123).
    Thứ tự: %USERPROFILE%\AI_ELEARNING_PRO_Projects → %LOCALAPPDATA% → thư mục cấu hình.
    """
    candidates = [Path.home() / "AI_ELEARNING_PRO_Projects"]
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / APP_NAME / "Projects")
    candidates.append(app_data_dir() / "Projects")
    for c in candidates:
        if ensure_writable_dir(c):
            return c
    return candidates[-1]
