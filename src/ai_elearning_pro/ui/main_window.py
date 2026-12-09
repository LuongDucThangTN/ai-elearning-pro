from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QThreadPool, Qt
from PySide6.QtWidgets import (QListWidget, QMainWindow, QMessageBox, QSplitter, QStackedWidget, QStatusBar,
                               QWidget, QHBoxLayout)

from ..infra.config import AppConfig
from ..infra.environment import EnvironmentInfo, detect_environment
from ..readers.slide_renderer import render_previews
from ..services.project_service import Project, ProjectService
from .pages.home import HomePage
from .pages.placeholder import PlaceholderPage
from .pages.project import ProjectPage
from .pages.title import TitlePage
from ..analyzers.factory import make_title_generator
from ..analyzers.title_generator import HeuristicTitleGenerator
from ..services.title_service import TitleService, WriteBlocked
from .widgets.log_panel import LogPanel
from .worker import Job

log = logging.getLogger(__name__)

MODULES = [
    ("Trang chủ", None), ("Quản lý dự án", None),
    ("Phân tích PowerPoint", "Giai đoạn 6"), ("Tạo Title iSpring", "Giai đoạn 6"),
    ("Tạo Speaker Notes", "Giai đoạn 7"), ("Phân tích Audio", "Giai đoạn 8"),
    ("Phân tích Video", "Giai đoạn 8"), ("Ghép Media với slide", "Giai đoạn 9"),
    ("Đồng bộ Narration iSpring", "Giai đoạn 10"), ("Kiểm tra kết quả", "Giai đoạn 10"),
    ("Báo cáo", "Giai đoạn 11"), ("Cài đặt", "Giai đoạn 5 (bổ sung)"),
]


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.service = ProjectService(Path(config.resolve_workspace()))
        log.info("Thư mục dự án: %s", config.workspace_dir)
        self.project: Project | None = None
        self.env = EnvironmentInfo()
        self.pool = QThreadPool.globalInstance()
        self._jobs: set[Job] = set()
        self.setWindowTitle("AI E-LEARNING PRO")
        self.resize(1400, 860)

        self.nav = QListWidget()
        self.nav.addItems([m[0] for m in MODULES])
        self.nav.setFixedWidth(220)
        self.stack = QStackedWidget()
        self.home = HomePage()
        self.project_page = ProjectPage()
        self.stack.addWidget(self.home)
        self.stack.addWidget(self.project_page)
        self.title_page = TitlePage()
        self.title_service = TitleService(config.confidence_threshold)
        for i, (name, phase) in enumerate(MODULES[2:], start=2):
            self.stack.addWidget(self.title_page if i == 3 else PlaceholderPage(name, phase))
        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)

        self.log_panel = LogPanel()
        right = QSplitter(Qt.Vertical)
        right.addWidget(self.stack)
        right.addWidget(self.log_panel)
        right.setSizes([680, 160])
        central = QWidget()
        lay = QHBoxLayout(central)
        lay.addWidget(self.nav)
        lay.addWidget(right, 1)
        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar())

        self.home.new_project.connect(self.create_project)
        self.home.open_project.connect(self.open_project)
        self.project_page.btn_rescan.clicked.connect(self.rescan)
        self.project_page.btn_previews.clicked.connect(self.make_previews)
        self.project_page.btn_folder.clicked.connect(self.open_folder)
        self.title_page.propose_requested.connect(self.propose_titles)
        self.title_page.auto_requested.connect(self.auto_fill_titles)
        self.home.quick_auto.connect(self.quick_auto)
        self.title_page.write_requested.connect(self.write_titles)
        self.title_page.title_edited.connect(
            lambda pid, t: self.project and self.title_service.update_title(self.project, pid, t))
        self.nav.setCurrentRow(0)
        self._refresh_recent()
        self._run(detect_environment, self._on_env, config.ffmpeg_path, busy="Đang kiểm tra môi trường…")

    # ---------- tiện ích ----------
    def _run(self, fn, on_done, *args, busy: str = "Đang xử lý…"):
        self.statusBar().showMessage(busy)
        job = Job(fn, *args)
        job.setAutoDelete(False)
        self._jobs.add(job)   # giữ tham chiếu để tín hiệu không bị hủy trước khi tới luồng giao diện

        def done(r):
            self._jobs.discard(job)
            self.statusBar().showMessage("Sẵn sàng", 3000)
            on_done(r)

        def failed(msg):
            self._jobs.discard(job)
            self._on_error(msg)

        job.signals.done.connect(done)
        job.signals.failed.connect(failed)
        self.pool.start(job)

    def _on_error(self, msg: str):
        self.statusBar().showMessage("Lỗi")
        QMessageBox.critical(self, "Lỗi", msg)

    def _on_env(self, env: EnvironmentInfo):
        self.env = env
        self.home.set_environment(env)
        log.info("iSpring: %s %s | PowerPoint: %s", env.ispring_name, env.ispring_version, env.powerpoint_version)

    def _refresh_recent(self):
        paths = [Path(p) for p in self.config.recent_projects if (Path(p) / "project.db").exists()]
        for p in self.service.list_projects():
            if p not in paths:
                paths.append(p)
        self.home.set_recent(paths)

    # ---------- dự án ----------
    def create_project(self, pptx: Path):
        self._run(lambda: self.service.create(pptx, ispring_version=self.env.ispring_version),
                  self._on_project_ready, busy=f"Đang tạo dự án từ {pptx.name}…")

    def open_project(self, root: Path):
        self._run(lambda: self.service.open(root), self._on_project_ready, busy="Đang mở dự án…")

    def _on_project_ready(self, project: Project):
        if self.project:
            self.project.close()
        self.project = project
        self.config.add_recent(str(project.root))
        self.config.save()
        self._refresh_recent()
        if not project.source_unchanged():
            log.warning("File gốc đã thay đổi hoặc không còn ở vị trí cũ kể từ khi tạo dự án")
        self.rescan()
        self._show_titles()
        self.nav.setCurrentRow(1)

    def rescan(self):
        if not self.project:
            return
        p = self.project
        self._run(lambda: self.service.scan(p),
                  lambda content: self.project_page.show_content(p.name, content, p.previews_dir),
                  busy="Đang đọc PowerPoint…")

    # ---------- Title iSpring ----------
    def _show_titles(self):
        if self.project:
            self.title_page.show_rows(self.title_service.rows(self.project), self.config.confidence_threshold)

    def propose_titles(self, source: str):
        if not self.project:
            QMessageBox.information(self, "Chưa có dự án", "Hãy tạo hoặc mở một dự án trước.")
            return
        p = self.project
        gen = HeuristicTitleGenerator() if source == "heuristic" else make_title_generator(self.config)
        self._run(lambda: self.title_service.propose(p, gen), lambda _rows: self._show_titles(),
                  busy="AI đang đọc slide và đề xuất Title… (AI trên máy có thể mất vài phút)")

    def auto_fill_titles(self, source: str = "local", include_review: bool = True,
                         overwrite: bool = True, confirm: bool = True):
        if not self.project:
            QMessageBox.information(self, "Chưa có dự án", "Hãy tạo hoặc mở một dự án trước.")
            return
        if not self.env.ispring_write_supported:
            QMessageBox.warning(self, "Chưa hỗ trợ", "Phiên bản iSpring Suite trên máy chưa được kiểm chứng cơ chế ghi Title.")
            return
        if confirm:
            what = "mọi slide" if include_review else f"các slide AI chắc chắn (≥ {self.config.confidence_threshold:.0%})"
            ok = QMessageBox.question(
                self, "Tự động điền Title",
                f"AI sẽ đặt Title và tự ghi vào Slide Properties iSpring cho {what}.\n"
                f"{'Title iSpring đã có sẽ bị ghi đè.' if overwrite else 'Title iSpring đã có được giữ nguyên.'}\n\n"
                "File gốc không bị sửa: kết quả được lưu thành file MỚI cạnh file gốc.\nTiếp tục?")
            if ok != QMessageBox.Yes:
                return
        p = self.project
        gen = HeuristicTitleGenerator() if source == "heuristic" else make_title_generator(self.config)
        supported = self.env.ispring_write_supported

        def done(rep):
            self._show_titles()
            self.rescan()
            self.nav.setCurrentRow(3)
            res, out = rep["result"], rep["output"]
            review = rep.get("review", [])
            left = [r.index for r in rep["skipped"] if r.status.value == "can_kiem_tra"]
            msg = f"Đã tự động điền {rep['written']} Title."
            if res is not None and not res.verified:
                QMessageBox.warning(self, "Kiểm chứng thất bại", f"Các slide không khớp: {res.mismatches}")
                return
            if review:
                msg += f"\n\n⚠️ {len(review)} slide AI chưa chắc chắn, đã điền nhưng nên xem lại (đánh dấu vàng): " \
                       f"{', '.join(map(str, review))}.\nSửa trong bảng rồi bấm Ghi nếu cần."
            if left:
                msg += f"\n\n{len(left)} slide chưa điền: {', '.join(map(str, left))}."
            if out:
                msg += f"\n\nFile kết quả (mở bằng PowerPoint → iSpring → Slide Properties):\n{out}"
            box = QMessageBox(QMessageBox.Information, "Hoàn tất", msg, parent=self)
            open_btn = box.addButton("Mở thư mục chứa file", QMessageBox.ActionRole) if out else None
            box.addButton(QMessageBox.Ok)
            box.exec()
            if out and box.clickedButton() is open_btn:
                self._open_path(out.parent)
        self._run(lambda: self.title_service.auto_fill(p, gen, supported, include_review, overwrite), done,
                  busy="⚡ AI đang đặt và điền Title… (AI trên máy mất khoảng 15–20 giây mỗi slide)")

    def quick_auto(self, pptx: Path):
        """Trang chủ: chọn file → tạo dự án → tự động điền Title → xuất file mới."""
        def created(project):
            self._on_project_ready(project)
            self.auto_fill_titles("local", True, True, confirm=False)
        ok = QMessageBox.question(
            self, "Tự động điền Title",
            f"AI sẽ đặt Title cho các slide của\n{pptx.name}\nvà ghi vào Slide Properties iSpring "
            "cho TOÀN BỘ slide (Title iSpring đã có sẽ được đặt lại).\n\n"
            "File gốc không bị sửa: kết quả là file MỚI cạnh file gốc.\nTiếp tục?")
        if ok != QMessageBox.Yes:
            return
        self._run(lambda: self.service.create(pptx, ispring_version=self.env.ispring_version),
                  created, busy=f"Đang tạo dự án từ {pptx.name}…")

    def _open_path(self, path: Path):
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def write_titles(self, rows: list):
        if not self.project:
            return
        if not rows:
            QMessageBox.information(self, "Chưa chọn", "Hãy đánh dấu cột Ghi cho các slide muốn ghi Title.")
            return
        preview = "\n".join(f"Slide {r.index}: {r.title or '(xóa, dùng tiêu đề PowerPoint)'}" for r in rows[:15])
        more = f"\n… và {len(rows) - 15} slide khác" if len(rows) > 15 else ""
        overwrite = [r for r in rows if r.current and r.current != r.title]
        warn = f"\n\n⚠️ {len(overwrite)} slide đã có Title iSpring sẽ bị thay." if overwrite else ""
        ok = QMessageBox.question(
            self, "Xác nhận ghi Title",
            f"Ghi {len(rows)} Title vào Slide Properties của iSpring trong bản làm việc?\n"
            f"(File gốc không bị sửa; bản làm việc được sao lưu trước khi ghi.)\n\n{preview}{more}{warn}")
        if ok != QMessageBox.Yes:
            return
        p = self.project
        supported = self.env.ispring_write_supported

        def done(res):
            self._show_titles()
            self.rescan()
            if res.verified:
                QMessageBox.information(self, "Đã ghi",
                    f"Đã ghi và kiểm chứng {len(res.written)} Title.\n\nFile làm việc:\n{p.work_pptx}\n\n"
                    "Hãy mở file này trong PowerPoint → iSpring → Slide Properties để xem.")
            else:
                QMessageBox.warning(self, "Kiểm chứng thất bại", f"Các slide không khớp: {res.mismatches}")
        self._run(lambda: self.title_service.write_confirmed(p, rows, supported), done, busy="Đang ghi Title…")

    def make_previews(self):
        if not self.project:
            return
        p = self.project
        self._run(lambda: render_previews(p.work_pptx, p.previews_dir), lambda _paths: self.rescan(),
                  busy="Đang xuất ảnh xem trước bằng PowerPoint…")

    def open_folder(self):
        if not self.project:
            return
        if sys.platform == "win32":
            os.startfile(self.project.root)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(self.project.root)])

    def closeEvent(self, e):
        if self.project:
            self.project.close()
        super().closeEvent(e)
