from ai_elearning_pro.analyzers.title_generator import TitleProposal
from ai_elearning_pro.infra.hashing import sha256_file
from ai_elearning_pro.readers.ispring_reader import find_project_dir, read_ispring_from_pptx
from ai_elearning_pro.services.export_service import export_output
from ai_elearning_pro.services.project_service import ProjectService
from ai_elearning_pro.services.title_service import TitleService


class FakeGen:
    name = "fake"

    def __init__(self, conf):
        self.conf = conf

    def generate(self, briefs):
        return [TitleProposal(b.index, f"AI {b.index}", self.conf[b.index - 1], "ok") for b in briefs]


def test_auto_fill_confident_only_keeps_existing_and_exports(tmp_path, ispring_pptx):
    src_hash = sha256_file(ispring_pptx)
    proj = ProjectService(tmp_path / "ws").create(ispring_pptx)
    rep = TitleService(0.75).auto_fill(proj, FakeGen([0.9, 0.9, 0.4]), write_supported=True,
                                       include_review=False, overwrite_existing=False)
    # slide 1: chắc chắn, chưa có Title -> ghi; slide 2: đã có TEST_TITLE_02 -> giữ; slide 3: chưa chắc -> bỏ qua
    assert rep["written"] == 1
    titles = [s.title for s in read_ispring_from_pptx(proj.work_pptx).slides]
    assert titles == ["AI 1", "TEST_TITLE_02", "Tiêu đề tiếng Việt – 03"]
    out = rep["output"]
    assert out.parent == ispring_pptx.parent and out.name == "Bai 1 - AI_TITLE.pptx"
    assert [s.title for s in read_ispring_from_pptx(out).slides] == titles
    info = read_ispring_from_pptx(out).presentation
    assert info.resource_folder.rstrip("\\").endswith("Bai 1 - AI_TITLE")
    assert (find_project_dir(out) / "audio2" / "50995eea" / "info.xml").exists()
    assert sha256_file(ispring_pptx) == src_hash
    proj.close()


def test_auto_fill_all_and_overwrite(tmp_path, ispring_pptx):
    proj = ProjectService(tmp_path / "ws").create(ispring_pptx)
    # mặc định: đặt lại toàn bộ Title, slide chưa chắc vẫn ghi nhưng được báo để xem lại
    rep = TitleService(0.75).auto_fill(proj, FakeGen([0.9, 0.9, 0.4]), True)
    assert rep["written"] == 3 and rep["review"] == [3]
    assert [s.title for s in read_ispring_from_pptx(proj.work_pptx).slides] == ["AI 1", "AI 2", "AI 3"]
    # xuất lần 2 không ghi đè file đã xuất
    out2 = export_output(proj)
    assert out2.name == "Bai 1 - AI_TITLE (2).pptx" and rep["output"].exists()
    proj.close()
