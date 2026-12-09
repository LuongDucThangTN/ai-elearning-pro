"""Xuất kết quả: sao chép bản làm việc (PPTX + thư mục iSpring) ra một file MỚI cạnh file gốc.

Không bao giờ ghi đè file gốc hay file đã tồn tại: nếu trùng tên thì thêm số thứ tự.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from ..readers.ispring_reader import find_project_dir
from ..writers import ispring_relocate
from .project_service import Project, _make_writable

log = logging.getLogger(__name__)


def _free_name(folder: Path, stem: str) -> Path:
    p = folder / f"{stem}.pptx"
    n = 2
    while p.exists() or p.with_suffix("").exists():
        p = folder / f"{stem} ({n}).pptx"
        n += 1
    return p


def export_output(project: Project, suffix: str = "AI_TITLE", dest_dir: Path | None = None) -> Path:
    src_row = project.db.get_project()
    source = Path(src_row["source_pptx"])
    candidates = [dest_dir] if dest_dir else [source.parent, project.root / "output"]
    last_err: Exception | None = None
    for folder in candidates:
        try:
            folder.mkdir(parents=True, exist_ok=True)
            out = _free_name(folder, f"{source.stem} - {suffix}")
            shutil.copy2(project.work_pptx, out)
            isp = find_project_dir(project.work_pptx)
            out_dir = None
            if isp:
                out_dir = out.with_suffix("")
                shutil.copytree(isp, out_dir)
                _make_writable(out_dir)
            _make_writable(out)
            ispring_relocate.relocate(out, out_dir)   # trỏ dữ liệu iSpring về file xuất ra
            log.info("Đã xuất kết quả: %s", out)
            return out
        except OSError as e:
            log.warning("Không xuất được vào %s: %s", folder, e)
            last_err = e
    raise OSError(f"Không xuất được file kết quả: {last_err}")
