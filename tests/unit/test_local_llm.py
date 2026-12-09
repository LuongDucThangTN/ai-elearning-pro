import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from ai_elearning_pro.analyzers.local_llm import LocalLLMTitleGenerator, list_local_models
from ai_elearning_pro.analyzers.slide_analyzer import brief_deck
from ai_elearning_pro.analyzers.title_generator import TitleGenerationError
from ai_elearning_pro.readers.pptx_reader import read_presentation


class _H(BaseHTTPRequestHandler):
    bodies = []
    max_batch = 0      # >0: giả lập lỗi vượt ngữ cảnh khi lô lớn hơn

    def log_message(self, *a):
        pass

    def _json(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._json({"data": [{"id": "text-embedding-nomic"}, {"id": "qwen2.5-7b-instruct"}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _H.bodies.append(body)
        user = body["messages"][1]["content"]
        asked = user.rsplit("Hãy đặt Title cho các slide:", 1)[1].split(".")[0]
        idx = [int(x) for x in asked.split(",")]
        if _H.max_batch and len(idx) > _H.max_batch:
            err = json.dumps({"error": "Engine protocol predict stream returned an error: "
                              "{\"code\":500,\"message\":\"Context size has been exceeded.\"}"}).encode()
            self.send_response(400)
            self.send_header("Content-Length", str(len(err)))
            self.end_headers()
            self.wfile.write(err)
            return
        content = "```json\n" + json.dumps({"slides": [
            {"index": i, "title": f"Tiêu đề {i}", "confidence": 0.95, "reason": "ok"} for i in idx]}) + "\n```"
        self._json({"choices": [{"message": {"content": content}}]})


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), _H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    _H.bodies.clear()
    _H.max_batch = 0
    yield f"http://127.0.0.1:{srv.server_port}/v1"
    srv.shutdown()


def test_lists_models_without_embeddings(server):
    assert list_local_models(server) == ["qwen2.5-7b-instruct"]


def test_generates_titles_in_chunks(server, plain_pptx):
    gen = LocalLLMTitleGenerator(base_url=server, chunk=2)
    ps = gen.generate(brief_deck(read_presentation(plain_pptx)))
    assert [p.title for p in ps] == ["Tiêu đề 1", "Tiêu đề 2", "Tiêu đề 3"]
    assert len(_H.bodies) == 2
    b = _H.bodies[0]
    assert b["model"] == "qwen2.5-7b-instruct"
    assert b["response_format"]["type"] == "json_schema"
    # lô thứ hai biết Title đã đặt ở lô trước
    assert "Tiêu đề 1" in _H.bodies[1]["messages"][1]["content"]


def test_clear_error_when_server_down(plain_pptx, monkeypatch):
    import ai_elearning_pro.analyzers.local_llm as m
    monkeypatch.setattr(m, "CANDIDATE_URLS", ("http://127.0.0.1:9/v1",))
    gen = LocalLLMTitleGenerator(base_url="http://127.0.0.1:9/v1", auto_start=False)
    with pytest.raises(TitleGenerationError, match="LM Studio"):
        gen.generate(brief_deck(read_presentation(plain_pptx)))


def test_factory_defaults_to_free_local():
    from ai_elearning_pro.analyzers.factory import make_title_generator
    from ai_elearning_pro.infra.config import AppConfig
    cfg = AppConfig()
    assert cfg.ai_provider == "local" and not cfg.allow_cloud_ai
    assert make_title_generator(cfg).name == "local"
    cfg.ai_provider = "claude"
    with pytest.raises(TitleGenerationError):
        make_title_generator(cfg)          # API trả phí bị chặn khi chưa bật


def test_find_server_skips_non_lmstudio_port(server, monkeypatch):
    import ai_elearning_pro.analyzers.local_llm as m
    monkeypatch.setattr(m, "CANDIDATE_URLS", ("http://127.0.0.1:9/v1", server))
    assert m.find_server("http://127.0.0.1:9/v1") == (server, ["qwen2.5-7b-instruct"])


def test_auto_starts_lmstudio_when_server_down(server, plain_pptx, monkeypatch):
    import ai_elearning_pro.analyzers.local_llm as m
    import ai_elearning_pro.analyzers.lmstudio_control as c
    monkeypatch.setattr(m, "CANDIDATE_URLS", ("http://127.0.0.1:9/v1",))
    calls = []
    monkeypatch.setattr(c, "ensure_server", lambda model="", port=1235: calls.append(model) or server)
    gen = LocalLLMTitleGenerator(base_url="http://127.0.0.1:9/v1")
    props = gen.generate(brief_deck(read_presentation(plain_pptx)))
    assert calls and props


def test_auto_start_error_is_reported(plain_pptx, monkeypatch):
    import ai_elearning_pro.analyzers.local_llm as m
    import ai_elearning_pro.analyzers.lmstudio_control as c
    monkeypatch.setattr(m, "CANDIDATE_URLS", ("http://127.0.0.1:9/v1",))

    def boom(model="", port=1235):
        raise c.LMStudioError("Không tìm thấy LM Studio")
    monkeypatch.setattr(c, "ensure_server", boom)
    gen = LocalLLMTitleGenerator(base_url="http://127.0.0.1:9/v1")
    with pytest.raises(TitleGenerationError, match="Không tự bật được AI"):
        gen.generate(brief_deck(read_presentation(plain_pptx)))


def test_pick_model_prefers_configured_llm():
    from ai_elearning_pro.analyzers.lmstudio_control import pick_model
    models = [
        {"type": "embedding", "modelKey": "nomic-embed"},
        {"type": "llm", "modelKey": "llama-3.2-1b"},
        {"type": "llm", "modelKey": "qwen2.5-7b-instruct", "path": "lmstudio-community/Qwen2.5-7B-Instruct-GGUF"},
    ]
    assert pick_model(models, "qwen2.5-7b") == "qwen2.5-7b-instruct"
    assert pick_model(models) == "llama-3.2-1b"
    assert pick_model([{"type": "embedding", "modelKey": "x"}]) is None


def test_splits_batch_when_context_exceeded(server, plain_pptx):
    _H.max_batch = 1
    briefs = brief_deck(read_presentation(plain_pptx))
    props = LocalLLMTitleGenerator(base_url=server, auto_start=False).generate(briefs)
    assert [p.index for p in props] == [b.index for b in briefs]
    assert all(p.title.startswith("Tiêu đề") for p in props)
