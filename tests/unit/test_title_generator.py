import json
from types import SimpleNamespace

from ai_elearning_pro.analyzers.slide_analyzer import brief_deck
from ai_elearning_pro.analyzers.title_generator import (ClaudeTitleGenerator, HeuristicTitleGenerator,
                                                        postprocess)
from ai_elearning_pro.readers.pptx_reader import read_presentation


def test_heuristic(plain_pptx):
    briefs = brief_deck(read_presentation(plain_pptx))
    ps = HeuristicTitleGenerator().generate(briefs)
    assert [p.title for p in ps] == ["Giới thiệu môi trường", "Mục tiêu bài học", "Tiêu đề giả trong textbox"]
    assert all(p.confidence <= 0.5 for p in ps)


def test_postprocess_flags_missing_duplicates_and_long(plain_pptx):
    briefs = brief_deck(read_presentation(plain_pptx))
    raw = [{"index": 1, "title": "Môi trường.", "confidence": 0.9, "reason": "r"},
           {"index": 2, "title": "môi trường", "confidence": 1.4, "reason": "r"}]
    ps = postprocess(briefs, raw)
    assert ps[0].title == "Môi trường"               # bỏ dấu chấm cuối
    assert "trùng với slide khác" in ps[0].warnings and ps[0].confidence <= 0.6
    assert ps[2].confidence == 0.0 and "thiếu đề xuất" in ps[2].warnings
    long = postprocess(briefs[:1], [{"index": 1, "title": "x" * 120, "confidence": 0.9, "reason": ""}])
    assert long[0].confidence <= 0.5


class FakeMessages:
    def __init__(self):
        self.calls = []

    def create(self, **kw):
        self.calls.append(kw)
        asked = [int(x) for x in kw["messages"][0]["content"][-1]["text"].split(":")[1].strip(" .").split(",")]
        data = {"slides": [{"index": i, "title": f"Title {i}", "confidence": 0.9, "reason": "ok"} for i in asked]}
        return SimpleNamespace(stop_reason="end_turn", usage=SimpleNamespace(input_tokens=10, output_tokens=5),
                               content=[SimpleNamespace(type="text", text=json.dumps(data))])


def test_claude_generator_request_shape(plain_pptx):
    import pytest
    pytest.importorskip("anthropic")   # gói [cloud] trả phí không cài mặc định
    fake = FakeMessages()
    client = SimpleNamespace(beta=SimpleNamespace(messages=fake))
    gen = ClaudeTitleGenerator(client=client)
    ps = gen.generate(brief_deck(read_presentation(plain_pptx)))
    assert [p.title for p in ps] == ["Title 1", "Title 2", "Title 3"]
    kw = fake.calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["fallbacks"] == "default"
    assert "thinking" not in kw and "temperature" not in kw


def test_postprocess_hides_cjk_reason_and_flags_cjk_title(plain_pptx):
    briefs = brief_deck(read_presentation(plain_pptx))[:2]
    ps = postprocess(briefs, [
        {"index": 1, "title": "Giới thiệu", "confidence": 0.95, "reason": "标题简洁且准确"},
        {"index": 2, "title": "目标", "confidence": 0.95, "reason": "ok"}])
    assert "标" not in ps[0].reason and ps[0].confidence == 0.95
    assert ps[1].confidence <= 0.3


def test_brief_includes_narration(ispring_pptx):
    briefs = brief_deck(read_presentation(ispring_pptx))
    assert briefs[0].narration == ""
    assert "video 35s" in briefs[2].narration and "Narration iSpring" in briefs[2].as_prompt_block()
