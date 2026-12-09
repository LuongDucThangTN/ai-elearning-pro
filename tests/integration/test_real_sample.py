"""Kiểm thử với file iSpring thật (không đưa lên GitHub).

Đặt biến môi trường AIEP_SAMPLE_PPTX trỏ tới một PPTX đã được iSpring Suite lưu, ví dụ:
    set AIEP_SAMPLE_PPTX=J:\\...\\1. LESSON-1-THE-ENVIRONMENT - AUTO_TEST.pptx
"""
import os
from pathlib import Path

import pytest

from ai_elearning_pro.readers.ispring_reader import find_project_dir, read_media_clip
from ai_elearning_pro.readers.pptx_reader import read_presentation

SAMPLE = os.environ.get("AIEP_SAMPLE_PPTX")
pytestmark = pytest.mark.skipif(not SAMPLE, reason="chưa đặt AIEP_SAMPLE_PPTX")


def test_real_ispring_file():
    p = Path(SAMPLE)
    before = p.read_bytes()
    c = read_presentation(p)
    assert c.ispring.present
    ids = {s.ispring.slide_id for s in c.slides}
    for t in c.ispring.tracks:
        assert t.slide_id in ids, f"track {t.resource} trỏ tới slide không tồn tại"
    d = find_project_dir(p)
    if d:
        for t in c.ispring.tracks:
            clip = read_media_clip(d, t.kind, t.resource)
            assert clip.exists, f"thiếu media {t.kind}2/{t.resource}"
            assert clip.duration_ms == t.duration_ms
    assert p.read_bytes() == before
