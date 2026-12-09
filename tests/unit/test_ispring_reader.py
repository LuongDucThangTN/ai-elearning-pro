from ai_elearning_pro.readers.ispring_reader import (find_project_dir, read_ispring_from_pptx, read_media_clip,
                                                     read_presentations2)
from ai_elearning_pro.readers.pptx_reader import read_presentation
from conftest import SLIDE_IDS


def test_slide_properties_title_from_tag(ispring_pptx):
    d = read_ispring_from_pptx(ispring_pptx)
    assert [s.title for s in d.slides] == [None, "TEST_TITLE_02", "Tiêu đề tiếng Việt – 03"]
    assert [s.slide_id for s in d.slides] == SLIDE_IDS
    assert d.slides[1].advance_time == 23.897


def test_presentation_info_and_narration(ispring_pptx):
    info = read_ispring_from_pptx(ispring_pptx).presentation
    assert info.present and info.project_version == "9.3"
    assert info.uuid == "{0FF12BAD-FB09-4E97-AEF2-C5FA0EB7ED7F}"
    kinds = {(t.kind, t.resource, t.slide_id, t.duration_ms) for t in info.tracks}
    assert kinds == {("audio", "50995eea", SLIDE_IDS[1], 23897), ("video", "a47b11f4", SLIDE_IDS[2], 34968)}


def test_ispring_title_is_separate_from_ppt_title(ispring_pptx):
    c = read_presentation(ispring_pptx)
    s2 = c.slides[1]
    assert s2.title_placeholder == "Mục tiêu bài học"
    assert s2.ispring.title == "TEST_TITLE_02"
    assert c.slide_by_ispring_id(SLIDE_IDS[2]).index == 3


def test_project_folder(ispring_pptx):
    d = find_project_dir(ispring_pptx)
    assert d is not None and d.name == "Bai 1"
    a = read_media_clip(d, "audio", "50995eea")
    v = read_media_clip(d, "video", "a47b11f4")
    assert a.exists and a.duration_ms == 23897 and a.files[0].name == "5e798511.wav"
    assert v.exists and v.duration_ms == 34968
    assert not read_media_clip(d, "audio", "khongco").exists
    assert read_presentations2(d) == ["audio2\\50995eea", "video2\\a47b11f4"]


def test_plain_pptx_has_no_ispring(plain_pptx):
    d = read_ispring_from_pptx(plain_pptx)
    assert not d.presentation.present
    assert all(s.title is None for s in d.slides)
    assert find_project_dir(plain_pptx) is None
