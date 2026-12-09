import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")


def test_main_window_shows_project(tmp_path, ispring_pptx, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    from ai_elearning_pro.infra.config import AppConfig
    from ai_elearning_pro.ui.main_window import MODULES, MainWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    win = MainWindow(AppConfig(workspace_dir=str(tmp_path / "ws")))
    assert win.nav.count() == len(MODULES) == 12
    project = win.service.create(ispring_pptx)
    content = win.service.scan(project)
    win.project_page.show_content(project.name, content, project.previews_dir)
    t = win.project_page.table
    assert t.rowCount() == 3
    assert t.item(1, 2).text() == "TEST_TITLE_02"
    assert t.item(0, 2).text() == "(mặc định)"
    assert "slide002" in t.item(1, 3).text() and "01-3" in t.item(2, 4).text()
    win.pool.waitForDone(5000)
    project.close()
    win.close()


def test_title_page_flow(tmp_path, ispring_pptx, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    from ai_elearning_pro.analyzers.title_generator import HeuristicTitleGenerator
    from ai_elearning_pro.infra.config import AppConfig
    from ai_elearning_pro.ui.main_window import MainWindow
    from PySide6.QtCore import Qt

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    win = MainWindow(AppConfig(workspace_dir=str(tmp_path / "ws")))
    win.pool.waitForDone(5000)
    project = win.service.create(ispring_pptx)
    win.project = project
    win.title_service.propose(project, HeuristicTitleGenerator())
    win._show_titles()
    page = win.title_page
    assert page.table.rowCount() == 3
    page.table.item(0, 4).setText("Mở đầu")          # sửa tay -> tự đánh dấu Ghi + Đã xác nhận
    rows = page.checked_rows()
    assert [(r.index, r.title) for r in rows] == [(1, "Mở đầu")]
    res = win.title_service.write_confirmed(project, rows, write_supported=True)
    assert res.verified
    project.close()
    win.close()
