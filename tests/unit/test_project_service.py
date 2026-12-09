import pytest

from ai_elearning_pro.infra.hashing import sha256_file
from ai_elearning_pro.services.project_service import ProjectError, ProjectService


def test_create_project_copies_without_touching_source(tmp_path, ispring_pptx):
    src_hash = sha256_file(ispring_pptx)
    svc = ProjectService(tmp_path / "ws")
    p = svc.create(ispring_pptx, ispring_version="11.25.9002")
    assert sha256_file(ispring_pptx) == src_hash
    assert p.source_unchanged()
    assert p.work_pptx.exists() and p.work_pptx != ispring_pptx
    assert sha256_file(p.work_pptx) == src_hash
    # thư mục iSpring đi kèm được sao chép, cùng tên với bản làm việc
    assert (p.work_ispring_dir / "audio2" / "50995eea" / "info.xml").exists()
    assert (p.root / "source" / "Bai 1.pptx").exists()
    rows = p.db.slides()
    assert [r["ispring_title"] for r in rows] == [None, "TEST_TITLE_02", "Tiêu đề tiếng Việt – 03"]
    assert rows[1]["title_ppt"] == "Mục tiêu bài học"
    p.close()


def test_open_and_list(tmp_path, plain_pptx):
    svc = ProjectService(tmp_path / "ws")
    p = svc.create(plain_pptx, name="Bài: 1?")
    root = p.root
    p.close()
    assert root.name == "Bài_ 1_"            # ký tự không hợp lệ trên Windows được thay
    assert svc.list_projects() == [root]
    p2 = svc.open(root)
    assert p2.name == "Bài_ 1_" and len(p2.db.slides()) == 3
    p2.close()


def test_same_name_creates_new_folder(tmp_path, plain_pptx):
    svc = ProjectService(tmp_path / "ws")
    a = svc.create(plain_pptx)
    b = svc.create(plain_pptx)
    assert a.root != b.root
    a.close(); b.close()


def test_detects_source_change(tmp_path, plain_pptx):
    svc = ProjectService(tmp_path / "ws")
    p = svc.create(plain_pptx)
    plain_pptx.write_bytes(plain_pptx.read_bytes() + b"x")
    assert not p.source_unchanged()
    p.close()


def test_rejects_non_pptx(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    with pytest.raises(ProjectError):
        ProjectService(tmp_path / "ws").create(f)


def test_copies_are_writable_even_if_source_readonly(tmp_path, ispring_pptx):
    import os
    import shutil
    import stat
    d = ispring_pptx.with_suffix("")
    for p in [ispring_pptx, *d.rglob("*")]:
        if p.is_file():
            p.chmod(stat.S_IREAD)
    try:
        proj = ProjectService(tmp_path / "ws").create(ispring_pptx)
        info = proj.work_ispring_dir / "audio2" / "50995eea" / "info.xml"
        assert os.access(info, os.W_OK) and os.access(proj.work_pptx, os.W_OK)
        root = proj.root
        proj.close()
        shutil.rmtree(root)          # xóa dự án không bị lỗi quyền
    finally:
        for p in [ispring_pptx, *d.rglob("*")]:
            p.chmod(stat.S_IREAD | stat.S_IWRITE | (stat.S_IEXEC if p.is_dir() else 0))
