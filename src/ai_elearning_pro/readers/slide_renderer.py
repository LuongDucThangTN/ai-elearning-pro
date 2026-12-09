"""Xuất ảnh xem trước từng slide bằng PowerPoint COM (chỉ Windows).

Mở file ở chế độ ReadOnly, không có cửa sổ, đóng lại ngay sau khi xuất. Không lưu file.
Trên máy không có PowerPoint/pywin32, trả về danh sách rỗng và giao diện hiển thị nội dung chữ.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)


def com_available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import win32com.client  # noqa: F401
        return True
    except ImportError:
        return False


def render_previews(pptx_path: Path, out_dir: Path, width: int = 960) -> list[Path]:
    if not com_available():
        log.warning("Không có PowerPoint COM: bỏ qua ảnh xem trước")
        return []
    import pythoncom
    import win32com.client

    out_dir.mkdir(parents=True, exist_ok=True)
    pythoncom.CoInitialize()
    app = pres = None
    created = False
    try:
        try:
            app = win32com.client.GetActiveObject("PowerPoint.Application")
        except Exception:
            app = win32com.client.DispatchEx("PowerPoint.Application")
            created = True
        # Open(FileName, ReadOnly, Untitled, WithWindow)
        pres = app.Presentations.Open(str(pptx_path.resolve()), True, False, False)
        h = int(width * pres.PageSetup.SlideHeight / pres.PageSetup.SlideWidth)
        paths = []
        for i in range(1, pres.Slides.Count + 1):
            p = out_dir / f"slide_{i:03d}.png"
            pres.Slides(i).Export(str(p.resolve()), "PNG", width, h)
            paths.append(p)
        log.info("Đã xuất %d ảnh xem trước", len(paths))
        return paths
    except Exception:
        log.exception("Lỗi khi xuất ảnh xem trước bằng PowerPoint COM")
        return []
    finally:
        if pres is not None:
            pres.Close()
        if created and app is not None and app.Presentations.Count == 0:
            app.Quit()
        pythoncom.CoUninitialize()
