"""Fixture: tạo PPTX mẫu bằng python-pptx và gắn tag iSpring đúng cấu trúc iSpring Suite 11.25."""
from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pytest
from pptx import Presentation
from pptx.util import Inches

P_NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TAG_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/tags"
TAG_CT = "application/vnd.openxmlformats-officedocument.presentationml.tags+xml"

SLIDE_IDS = ["{11111111-0000-0000-0000-000000000001}", "{11111111-0000-0000-0000-000000000002}",
             "{11111111-0000-0000-0000-000000000003}"]


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("\n", "&#xA;"))


def _tag_xml(tags: dict[str, str]) -> str:
    body = "".join(f'<p:tag name="{k}" val="{_esc(v)}"/>' for k, v in tags.items())
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<p:tagLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            f'xmlns:r="{R_NS}" xmlns:p="{P_NS}">{body}</p:tagLst>')


def build_plain_pptx(path: Path) -> Path:
    prs = Presentation()
    s1 = prs.slides.add_slide(prs.slide_layouts[0])
    s1.shapes.title.text = "Giới thiệu môi trường"
    s1.placeholders[1].text = "Bài 1"
    s1.notes_slide.notes_text_frame.text = "Ghi chú có sẵn"
    s2 = prs.slides.add_slide(prs.slide_layouts[1])
    s2.shapes.title.text = "Mục tiêu bài học"
    tf = s2.placeholders[1].text_frame
    tf.text = "Hiểu khái niệm môi trường"
    tf.add_paragraph().text = "Nêu được các thành phần"
    s3 = prs.slides.add_slide(prs.slide_layouts[6])  # blank, không có tiêu đề
    tb = s3.shapes.add_textbox(Inches(1), Inches(1), Inches(4), Inches(1))
    tb.text_frame.text = "Tiêu đề giả trong textbox"
    tbl = s3.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1)).table
    tbl.cell(0, 0).text, tbl.cell(0, 1).text = "Yếu tố", "Ví dụ"
    tbl.cell(1, 0).text, tbl.cell(1, 1).text = "Không khí", "Oxy"
    prs.save(str(path))
    return path


def add_ispring_tags(path: Path, slide_tags: list[dict[str, str]], pres_tags: dict[str, str]) -> Path:
    """Gắn tag kiểu iSpring vào presentation.xml và từng slide (ghi lại toàn bộ file zip)."""
    with zipfile.ZipFile(path) as z:
        files = {n: z.read(n) for n in z.namelist()}
        order = z.namelist()
    n = 0
    ct = files["[Content_Types].xml"].decode()

    def attach(part: str, root_close: str, tags: dict[str, str], inside_csld: bool):
        nonlocal n, ct
        n += 1
        tag_name = f"ppt/tags/tag{n}.xml"
        files[tag_name] = _tag_xml(tags).encode()
        order.append(tag_name)
        ct = ct.replace("</Types>", f'<Override PartName="/{tag_name}" ContentType="{TAG_CT}"/></Types>')
        d, f = part.rsplit("/", 1)
        rels_name = f"{d}/_rels/{f}.rels"
        rels = files[rels_name].decode()
        rid = f"rIdTag{n}"
        target = f"../tags/tag{n}.xml" if inside_csld else f"tags/tag{n}.xml"
        rels = rels.replace("</Relationships>",
                            f'<Relationship Id="{rid}" Type="{TAG_REL}" Target="{target}"/></Relationships>')
        files[rels_name] = rels.encode()
        xml = files[part].decode()
        cdl = f'<p:custDataLst><p:tags r:id="{rid}"/></p:custDataLst>'
        if inside_csld:   # slide: custDataLst là phần tử cuối của p:cSld
            xml = xml.replace("</p:cSld>", cdl + "</p:cSld>", 1)
        else:             # presentation: theo schema, custDataLst đứng trước kinsoku/defaultTextStyle
            xml = re.sub(r"(<p:kinsoku|<p:defaultTextStyle|<p:extLst>|</p:presentation>)", cdl + r"\1", xml, count=1)
        files[part] = xml.encode()

    attach("ppt/presentation.xml", "</p:presentation>", pres_tags, False)
    for i, tags in enumerate(slide_tags, start=1):
        if tags:
            attach(f"ppt/slides/slide{i}.xml", "</p:sld>", tags, True)
    files["[Content_Types].xml"] = ct.encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in order:
            z.writestr(name, files[name])
    return path


INFO2 = """<?xml version="1.0" encoding="UTF-8" standalone="no" ?>
<presentation2>
  <slides>
    <slide id="{a}" pptId="256"/>
    <slide id="{b}" pptId="257"/>
    <slide id="{c}" pptId="258"/>
  </slides>
  <narration>
    <audioTracks>
      <audioTrack duration="23897" muted="false" name="slide002" resource="50995eea" slideId="{b}" startTime="0" stepIndex="0" volume="1">
        <audio channels="2" format="s16" sampleRate="24000"/>
      </audioTrack>
    </audioTracks>
    <videoTracks>
      <videoTrack duration="34968" muted="false" name="01-3" resource="a47b11f4" slideId="{c}" startTime="0" stepIndex="0" volume="1">
        <video format="yuv420p" frameRate="29.97" height="1080" pixelAspectRatio="1" width="1920"/>
        <audio channels="2" format="fltp" sampleRate="48000"/>
      </videoTrack>
    </videoTracks>
  </narration>
</presentation2>
""".replace("{a}", SLIDE_IDS[0]).replace("{b}", SLIDE_IDS[1]).replace("{c}", SLIDE_IDS[2])


def _clip_xml(fn: str, dur: int) -> str:
    return ('<?xml version="1.0" encoding="UTF-8" standalone="no" ?>\n<mediaClip denoised="false" '
            'endTrimDuration="0" startTrimDuration="0" version="1">\n  <files>\n'
            f'    <file id="1" path="..\\files\\{fn}"/>\n  </files>\n  <dataChunks>\n    <fileChunk fileId="1">\n'
            f'      <range duration="{dur}" startTime="0"/>\n    </fileChunk>\n  </dataChunks>\n</mediaClip>\n')


@pytest.fixture
def plain_pptx(tmp_path) -> Path:
    return build_plain_pptx(tmp_path / "plain.pptx")


@pytest.fixture
def ispring_pptx(tmp_path) -> Path:
    """PPTX + thư mục dự án iSpring cùng tên, giống mẫu LESSON-1 đã xác minh."""
    p = build_plain_pptx(tmp_path / "Bai 1.pptx")
    slide_tags = [
        {"ISPRING_SLIDE_ID_2": SLIDE_IDS[0], "GENSWF_ADVANCE_TIME": "0.001"},
        {"GENSWF_SLIDE_TITLE": "TEST_TITLE_02", "ISPRING_SLIDE_ID_2": SLIDE_IDS[1], "GENSWF_ADVANCE_TIME": "23.897"},
        {"GENSWF_SLIDE_TITLE": "Tiêu đề tiếng Việt – 03", "ISPRING_SLIDE_ID_2": SLIDE_IDS[2],
         "GENSWF_ADVANCE_TIME": "34.968"},
    ]
    pres_tags = {
        "ISPRING_PROJECT_VERSION": "9.3",
        "ISPRING_UUID": "{0FF12BAD-FB09-4E97-AEF2-C5FA0EB7ED7F}",
        "ISPRING_RESOURCE_FOLDER": "J:\\Elearning\\Bai 1\\",
        "ISPRING_PRESENTATION_COURSE_TITLE": "Bai 1",
        "ISPRING_PRESENTATION_INFO_2": INFO2,
    }
    add_ispring_tags(p, slide_tags, pres_tags)
    d = p.with_suffix("")
    for kind, res, fn, dur in (("audio", "50995eea", "5e798511.wav", 23897), ("video", "a47b11f4", "03ec4fc2.mp4", 34968)):
        (d / f"{kind}2" / res).mkdir(parents=True)
        (d / f"{kind}2" / "files").mkdir(exist_ok=True)
        (d / f"{kind}2" / res / "info.xml").write_text(_clip_xml(fn, dur), encoding="utf-8")
        (d / f"{kind}2" / "files" / fn).write_bytes(b"\0" * 16)
    (d / "uuid").write_text("{0FF12BAD-FB09-4E97-AEF2-C5FA0EB7ED7F}")
    (d / "presentations2.xml").write_text(
        '<?xml version="1.0"?>\n<presentations>\n\t<presentation src="J:\\Elearning\\Bai 1.pptx">\n'
        '\t\t<resource src="audio2\\50995eea"/>\n\t\t<resource src="video2\\a47b11f4"/>\n'
        '\t</presentation>\n</presentations>\n', encoding="utf-8")
    return p
