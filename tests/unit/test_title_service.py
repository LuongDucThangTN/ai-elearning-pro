import pytest

from ai_elearning_pro.analyzers.title_generator import HeuristicTitleGenerator
from ai_elearning_pro.core.status import Status
from ai_elearning_pro.infra.backup import list_backups
from ai_elearning_pro.infra.hashing import sha256_file
from ai_elearning_pro.readers.ispring_reader import read_ispring_from_pptx
from ai_elearning_pro.services.project_service import ProjectService
from ai_elearning_pro.services.title_service import TitleService, WriteBlocked


def test_full_flow_propose_edit_write(tmp_path, ispring_pptx):
    src_hash = sha256_file(ispring_pptx)
    proj = ProjectService(tmp_path / "ws").create(ispring_pptx)
    svc = TitleService(threshold=0.75)
    rows = svc.propose(proj, HeuristicTitleGenerator())
    assert len(rows) == 3 and all(r.status == Status.NEEDS_REVIEW for r in rows)   # heuristic < ngưỡng
    svc.update_title(proj, rows[0].proposal_id, "Giới thiệu bài học")
    rows = svc.rows(proj)
    assert rows[0].status == Status.CONFIRMED and rows[0].title == "Giới thiệu bài học"

    with pytest.raises(WriteBlocked):
        svc.write_confirmed(proj, rows[:1], write_supported=False)

    res = svc.write_confirmed(proj, rows[:2], write_supported=True)
    assert res.verified
    titles = [s.title for s in read_ispring_from_pptx(proj.work_pptx).slides]
    assert titles[:2] == ["Giới thiệu bài học", "Mục tiêu bài học"]
    assert titles[2] == "Tiêu đề tiếng Việt – 03"           # slide không chọn: giữ nguyên
    info = read_ispring_from_pptx(proj.work_pptx).presentation
    assert str(proj.work_pptx.with_suffix("").name) in info.resource_folder   # đã trỏ về bản làm việc
    assert sha256_file(ispring_pptx) == src_hash                               # file gốc không đổi
    assert len(list_backups(proj.backups_dir)) == 1
    statuses = [r.status for r in svc.rows(proj)]
    assert statuses[:2] == [Status.WRITTEN, Status.WRITTEN]
    assert [r["kind"] for r in proj.db.write_ops()] == ["relocate", "title"]
    assert proj.db.slides()[0]["ispring_title"] == "Giới thiệu bài học"
    proj.close()
