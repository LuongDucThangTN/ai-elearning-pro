from pptx import Presentation

from ai_elearning_pro.readers.pptx_reader import read_presentation


def test_reads_titles_text_tables_notes(plain_pptx):
    c = read_presentation(plain_pptx)
    assert len(c.slides) == 3
    s1, s2, s3 = c.slides
    assert s1.title_placeholder == "Giới thiệu môi trường"
    assert s1.notes == "Ghi chú có sẵn"
    assert s2.texts == ["Hiểu khái niệm môi trường", "Nêu được các thành phần"]
    # slide không có placeholder tiêu đề: không được lấy textbox làm tiêu đề
    assert s3.title_placeholder is None
    assert "Tiêu đề giả trong textbox" in s3.texts
    assert s3.tables[0].rows == [["Yếu tố", "Ví dụ"], ["Không khí", "Oxy"]]
    assert "Không khí | Oxy" in s3.plain_text
    assert not c.ispring.present


def test_reader_does_not_modify_file(plain_pptx):
    before = plain_pptx.read_bytes()
    read_presentation(plain_pptx)
    assert plain_pptx.read_bytes() == before


def test_fixture_with_tags_still_opens_in_python_pptx(ispring_pptx):
    assert len(Presentation(str(ispring_pptx)).slides) == 3
