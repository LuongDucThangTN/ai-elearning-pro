"""Đường dẫn chuẩn của ứng dụng."""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

APP_NAME = "AI_ELEARNING_PRO"
log = logging.getLogger(__name__)


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    p = Path(base) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


def _known_documents_dir() -> Path | None:
    """Thư mục Documents thật trên Windows (kể cả khi bị chuyển sang OneDrive / ổ khác)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        from uuid import UUID

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]

        u = UUID("{FDD39AD0-238F-46AF-ADB4-6C85480369C7}")  # FOLDERID_Documents
        g = GUID(u.fields[0], u.fields[1], u.fields[2],
                 (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]))
        out = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(out)) != 0:
            return None
        path = Path(out.value)
        ctypes.windll.ole32.CoTaskMemFree(out)
        return path
    except Exception:
        return None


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
    """Chọn thư mục chứa dự án: Documents thật → %LOCALAPPDATA% → thư mục cấu hình."""
    candidates = []
    docs = _known_documents_dir()
    if docs:
        candidates.append(docs / "AI_ELEARNING_PRO_Projects")
    if os.environ.get("LOCALAPPDATA"):
        candidates.append(Path(os.environ["LOCALAPPDATA"]) / APP_NAME / "Projects")
    candidates.append(Path.home() / "Documents" / "AI_ELEARNING_PRO_Projects")
    candidates.append(app_data_dir() / "Projects")
    for c in candidates:
        if ensure_writable_dir(c):
            return c
    return candidates[-1]
