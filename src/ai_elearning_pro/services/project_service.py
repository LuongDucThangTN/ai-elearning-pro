"""Quản lý dự án: tạo, mở, quét lại PowerPoint. Không bao giờ ghi vào file gốc.

Cấu trúc một dự án trong workspace:
    <workspace>/<tên dự án>/
        project.db
        source/            bản sao chỉ-đọc của PPTX gốc (+ thư mục iSpring nếu có), để đối chiếu
        work/              bản làm việc: <tên>.pptx + thư mục dự án iSpring cùng tên
        backups/           sao lưu trước mỗi lần ghi
        previews/          ảnh xem trước slide
        reports/           báo cáo xuất ra
"""
from __future__ import annotations

import logging
import re
import shutil
import stat
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..core.models import PresentationContent
from ..infra.db import ProjectDB
from ..infra.hashing import sha256_file
from ..readers.ispring_reader import find_project_dir
from ..readers.pptx_reader import read_presentation

log = logging.getLogger(__name__)


class ProjectError(Exception):
    pass


def _make_writable(root: Path) -> None:
    """Bỏ thuộc tính chỉ-đọc trên bản sao (thư mục iSpring gốc có thể đặt ReadOnly)."""
    for p in [root, *root.rglob("*")]:
        mode = p.stat().st_mode
        if not mode & stat.S_IWRITE:
            p.chmod(mode | stat.S_IWRITE)


def _safe_name(name: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name or "du_an"


@dataclass
class Project:
    root: Path
    db: ProjectDB

    @property
    def name(self) -> str:
        return self.db.get_project()["name"]

    @property
    def work_pptx(self) -> Path:
        return self.root / self.db.get_project()["work_pptx"]

    @property
    def work_ispring_dir(self) -> Path:
        return self.work_pptx.with_suffix("")

    @property
    def backups_dir(self) -> Path:
        return self.root / "backups"

    @property
    def previews_dir(self) -> Path:
        return self.root / "previews"

    def source_unchanged(self) -> bool:
        """Kiểm tra file gốc của người dùng chưa bị thay đổi kể từ lúc tạo dự án."""
        row = self.db.get_project()
        src = Path(row["source_pptx"])
        return src.exists() and sha256_file(src) == row["source_hash"]

    def close(self) -> None:
        self.db.close()


class ProjectService:
    def __init__(self, workspace: Path):
        self.workspace = workspace

    def create(self, source_pptx: Path, name: str | None = None, ispring_version: str | None = None) -> Project:
        source_pptx = source_pptx.resolve()
        if not source_pptx.is_file() or source_pptx.suffix.lower() != ".pptx":
            raise ProjectError(f"Không phải file PPTX hợp lệ: {source_pptx}")
        name = _safe_name(name or source_pptx.stem)
        root = self.workspace / name
        if root.exists():
            root = self.workspace / f"{name}_{datetime.now():%Y%m%d_%H%M%S}"
        try:
            for sub in ("source", "work", "backups", "previews", "reports"):
                (root / sub).mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ProjectError(f"Không tạo được thư mục dự án tại {root}: {e}. "
                               "Hãy chọn thư mục khác trong Cài đặt.") from e

        src_hash = sha256_file(source_pptx)
        src_isp = find_project_dir(source_pptx)
        # bản sao tham chiếu
        shutil.copy2(source_pptx, root / "source" / source_pptx.name)
        # bản làm việc: giữ nguyên tên để thư mục iSpring đi kèm khớp tên
        work_pptx = root / "work" / source_pptx.name
        shutil.copy2(source_pptx, work_pptx)
        if src_isp:
            shutil.copytree(src_isp, root / "source" / src_isp.name)
            shutil.copytree(src_isp, work_pptx.with_suffix(""))
        for copied in (root / "source", root / "work"):
            _make_writable(copied)
        if sha256_file(work_pptx) != src_hash:
            raise ProjectError("Bản sao làm việc không khớp với file gốc")

        db = ProjectDB(root / "project.db")
        db.set_project(
            name=name,
            source_pptx=str(source_pptx),
            source_hash=src_hash,
            source_ispring_dir=str(src_isp) if src_isp else None,
            work_pptx=str(work_pptx.relative_to(root)),
            ispring_version=ispring_version,
        )
        project = Project(root, db)
        log.info("Đã tạo dự án %s tại %s (thư mục iSpring: %s)", name, root, "có" if src_isp else "không")
        self.scan(project)
        return project

    def open(self, root: Path) -> Project:
        dbp = root / "project.db"
        if not dbp.exists():
            raise ProjectError(f"Không tìm thấy project.db trong {root}")
        db = ProjectDB(dbp)
        if db.get_project() is None:
            db.close()
            raise ProjectError("Dự án hỏng: thiếu thông tin project")
        log.info("Đã mở dự án %s", root)
        return Project(root, db)

    def list_projects(self) -> list[Path]:
        if not self.workspace.exists():
            return []
        return sorted((p for p in self.workspace.iterdir() if (p / "project.db").exists()),
                      key=lambda p: p.stat().st_mtime, reverse=True)

    def scan(self, project: Project) -> PresentationContent:
        content = read_presentation(project.work_pptx)
        project.db.replace_slides(
            dict(
                idx=s.index,
                ppt_slide_id=s.ppt_slide_id,
                ispring_slide_id=s.ispring.slide_id,
                title_ppt=s.title_placeholder,
                ispring_title=s.ispring.title,
                text=s.plain_text,
                notes=s.notes,
            )
            for s in content.slides
        )
        return content
