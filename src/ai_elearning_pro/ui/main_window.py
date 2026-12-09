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
        for name, phase in MODULES[2:]:
            self.stack.addWidget(PlaceholderPage(name, phase))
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
        self.nav.setCurrentRow(1)

    def rescan(self):
        if not self.project:
            return
        p = self.project
        self._run(lambda: self.service.scan(p),
                  lambda content: self.project_page.show_content(p.name, content, p.previews_dir),
                  busy="Đang đọc PowerPoint…")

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
