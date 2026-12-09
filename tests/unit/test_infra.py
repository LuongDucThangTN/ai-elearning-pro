from ai_elearning_pro.core.status import Status
from ai_elearning_pro.infra.backup import list_backups, make_backup, restore_backup
from ai_elearning_pro.infra.config import AppConfig
from ai_elearning_pro.infra.db import ProjectDB
from ai_elearning_pro.infra.environment import EnvironmentInfo


def test_config_roundtrip(tmp_path):
    c = AppConfig(workspace_dir=str(tmp_path))
    c.add_recent("A"); c.add_recent("B"); c.add_recent("A")
    assert c.recent_projects == ["A", "B"]
    f = tmp_path / "cfg.json"
    c.save(f)
    c2 = AppConfig.load(f)
    assert c2.recent_projects == ["A", "B"] and c2.allow_cloud_ai is False


def test_backup_and_restore(tmp_path):
    work = tmp_path / "work"; work.mkdir()
    f = work / "a.pptx"; f.write_bytes(b"v1")
    d = work / "a"; d.mkdir(); (d / "x.xml").write_text("1")
    b = make_backup([f, d], tmp_path / "backups", "truoc_ghi")
    f.write_bytes(b"v2"); (d / "x.xml").write_text("2")
    restore_backup(b, work)
    assert f.read_bytes() == b"v1" and (d / "x.xml").read_text() == "1"
    assert len(list_backups(tmp_path / "backups")) == 2   # có thêm bản "truoc_khoi_phuc"


def test_db_proposals_and_write_log(tmp_path):
    with ProjectDB(tmp_path / "p.db") as db:
        pid = db.add_proposal(2, "title", "Mục tiêu bài học", 0.62, "ít chữ")
        db.set_proposal_status(pid, Status.NEEDS_REVIEW.value)
        r = db.proposals("title")[0]
        assert r["status"] == "can_kiem_tra" and r["confidence"] == 0.62
        db.log_write("b1", "title", "slide2", "ok", "h1", "h2")
        assert db.write_ops()[0]["result"] == "ok"


def test_status_labels():
    assert Status.WRITTEN.label == "Đã ghi thành công"
    assert Status("chua_ho_tro") is Status.UNSUPPORTED


def test_ispring_version_gate():
    assert EnvironmentInfo(ispring_version="11.25.9002").ispring_write_supported
    assert not EnvironmentInfo(ispring_version="11.8.3").ispring_write_supported
    assert not EnvironmentInfo().ispring_write_supported


def test_db_usable_from_worker_thread(tmp_path):
    import threading
    db = ProjectDB(tmp_path / "p.db")
    db.set_project(name="x", source_pptx="a", source_hash="h", work_pptx="w")
    out = []
    t = threading.Thread(target=lambda: out.append(db.get_project()["name"]))
    t.start(); t.join()
    assert out == ["x"]
    db.close()


def test_workspace_falls_back_when_unwritable(tmp_path, monkeypatch):
    import ai_elearning_pro.infra.paths as paths
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    blocker = tmp_path / "file_not_dir"
    blocker.write_text("x")
    c = AppConfig(workspace_dir=str(blocker / "sub"))   # không tạo được (cha là file)
    ws = c.resolve_workspace()
    assert ws != str(blocker / "sub")
    from pathlib import Path
    assert Path(ws).is_dir()


def test_project_error_when_workspace_unusable(tmp_path, plain_pptx):
    import pytest
    from ai_elearning_pro.services.project_service import ProjectError, ProjectService
    blocker = tmp_path / "f"; blocker.write_text("x")
    with pytest.raises(ProjectError):
        ProjectService(blocker / "ws").create(plain_pptx)


def test_default_workspace_avoids_documents(tmp_path, monkeypatch):
    import ai_elearning_pro.infra.paths as paths
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    ws = paths.default_workspace()
    assert ws == tmp_path / "AI_ELEARNING_PRO_Projects" and "Documents" not in ws.parts
