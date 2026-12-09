import zipfile

import pytest
from pptx import Presentation

from ai_elearning_pro.readers.ispring_reader import read_ispring_from_pptx
from ai_elearning_pro.writers.ispring_relocate import needs_relocation, relocate
from ai_elearning_pro.writers.ispring_title_writer import TitleWriteError, write_titles


def test_write_new_titles_on_plain_pptx(plain_pptx):
    r = write_titles(plain_pptx, {1: "Giới thiệu", 3: "Bảng yếu tố môi trường"})
    assert r.verified and r.written == {1: "Giới thiệu", 3: "Bảng yếu tố môi trường"}
    d = read_ispring_from_pptx(plain_pptx)
    assert [s.title for s in d.slides] == ["Giới thiệu", None, "Bảng yếu tố môi trường"]
    # PowerPoint/python-pptx vẫn mở được, tiêu đề hiển thị trên slide không đổi
    prs = Presentation(str(plain_pptx))
    assert prs.slides[0].shapes.title.text == "Giới thiệu môi trường"
    with zipfile.ZipFile(plain_pptx) as z:
        ct = z.read("[Content_Types].xml").decode()
        assert ct.count("presentationml.tags+xml") == 2


def test_overwrite_and_clear_existing_title(ispring_pptx):
    before = read_ispring_from_pptx(ispring_pptx).slides
    r = write_titles(ispring_pptx, {2: "Mục tiêu bài học", 3: ""})
    assert r.verified
    after = read_ispring_from_pptx(ispring_pptx).slides
    assert after[1].title == "Mục tiêu bài học"
    assert after[2].title is None                     # xóa: iSpring dùng lại tiêu đề PowerPoint
    assert after[1].slide_id == before[1].slide_id     # các tag khác giữ nguyên
    assert after[1].advance_time == 23.897
    assert len(Presentation(str(ispring_pptx)).slides) == 3


def test_untouched_parts_are_byte_identical(ispring_pptx):
    with zipfile.ZipFile(ispring_pptx) as z:
        before = {n: z.read(n) for n in z.namelist()}
    write_titles(ispring_pptx, {2: "X"})
    with zipfile.ZipFile(ispring_pptx) as z:
        after = {n: z.read(n) for n in z.namelist()}
    changed = {n for n in before if before[n] != after.get(n)}
    assert changed == {"ppt/tags/tag3.xml"}            # chỉ đúng part tag của slide 2


def test_rejects_bad_input(plain_pptx):
    with pytest.raises(TitleWriteError):
        write_titles(plain_pptx, {9: "x"})
    with pytest.raises(TitleWriteError):
        write_titles(plain_pptx, {1: "x" * 500})


def test_newlines_are_flattened(plain_pptx):
    write_titles(plain_pptx, {2: "Dòng 1\nDòng   2"})
    assert read_ispring_from_pptx(plain_pptx).slides[1].title == "Dòng 1 Dòng 2"


def test_relocate_points_to_work_copy(ispring_pptx):
    assert needs_relocation(ispring_pptx)
    old_uuid = read_ispring_from_pptx(ispring_pptx).presentation.uuid
    assert relocate(ispring_pptx, ispring_pptx.with_suffix(""))
    info = read_ispring_from_pptx(ispring_pptx).presentation
    assert info.uuid != old_uuid
    assert info.resource_folder.rstrip("\\").endswith("Bai 1")
    assert not needs_relocation(ispring_pptx)
    d = ispring_pptx.with_suffix("")
    assert (d / "uuid").read_text() == info.uuid
    assert "Bai 1.pptx" in (d / "presentations2.xml").read_text()
    assert len(info.tracks) == 2                       # narration giữ nguyên


def test_relocate_ignores_plain(plain_pptx):
    assert not needs_relocation(plain_pptx)
    assert not relocate(plain_pptx, None)
