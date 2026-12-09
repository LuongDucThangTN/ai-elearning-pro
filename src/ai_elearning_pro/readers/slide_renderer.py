"""Xuất ảnh xem trước từng slide bằng PowerPoint COM (chỉ Windows).

Mở file ở chế độ ReadOnly, không có cửa sổ, đóng lại ngay sau khi xuất. Không lưu file.
Trên máy không có PowerPoint/pywin32, trả về danh sách rỗng và giao diện hiển thị nội dung chữ.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger(__name__)

HUNG_POWERPOINT_HINT = (
    "PowerPoint không mở được bài trình bày qua COM. Thường là do có tiến trình POWERPNT.EXE "
    "đang chạy ẩn (không có cửa sổ). Hãy lưu các bài đang mở, đóng PowerPoint (hoặc End task "
    "POWERPNT trong Task Manager) rồi thử lại."
)


class PreviewError(RuntimeError):
    """Lỗi tạo ảnh xem trước, kèm thông điệp tiếng Việt cho người dùng."""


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
    except Exception as e:
        log.exception("Lỗi khi xuất ảnh xem trước bằng PowerPoint COM")
        hidden = app is not None and not created and _is_hidden(app)
        raise PreviewError(HUNG_POWERPOINT_HINT if (pres is None or hidden) else f"Lỗi PowerPoint: {e}") from e
    finally:
        if pres is not None:
            try:
                pres.Close()
            except Exception:
                log.warning("Không đóng được bài trình bày tạm")
        if created and app is not None and app.Presentations.Count == 0:
            app.Quit()
        pythoncom.CoUninitialize()


def _is_hidden(app) -> bool:
    try:
        return not bool(app.Visible)
    except Exception:
        return True
