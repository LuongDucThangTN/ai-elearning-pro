"""AI chạy cục bộ, miễn phí: gọi server của LM Studio (hoặc Ollama) trên máy người dùng.

LM Studio > Developer > Start Server mở endpoint tương thích OpenAI tại http://localhost:1234/v1.
Không gửi dữ liệu ra Internet. Dùng urllib của Python, không cần cài thêm gói.
"""
from __future__ import annotations

import base64
import json
import logging
import subprocess
import urllib.error
import urllib.request

from .slide_analyzer import SlideBrief
from .title_generator import CHUNK, LANG_TEXT, SCHEMA, SYSTEM_PROMPT, TitleGenerationError, TitleProposal, postprocess

log = logging.getLogger(__name__)

DEFAULT_URL = "http://localhost:1234/v1"
# Cổng 1234 có thể bị phần mềm khác chiếm (đã gặp trên máy thật): thử thêm 1235.
CANDIDATE_URLS = ("http://localhost:1234/v1", "http://localhost:1235/v1")


def find_server(preferred: str = DEFAULT_URL) -> tuple[str, list[str]] | None:
    """Tìm server LM Studio đang chạy. Trả về (url, danh sách mô hình) hoặc None."""
    for url in dict.fromkeys((preferred, *CANDIDATE_URLS)):
        models = list_local_models(url)
        if models:
            return url, models
    return None


def list_local_models(base_url: str = DEFAULT_URL, timeout: float = 3.0) -> list[str]:
    """Danh sách mô hình server cục bộ đang phục vụ. Rỗng nếu server chưa chạy."""
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/models", timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        return [m["id"] for m in data.get("data", []) if "embed" not in m["id"].lower()]
    except (urllib.error.URLError, OSError, ValueError, KeyError):
        return []


class ContextOverflow(TitleGenerationError):
    """Server báo vượt giới hạn ngữ cảnh: chia lô nhỏ hơn rồi thử lại."""


class LocalLLMTitleGenerator:
    name = "local"

    def __init__(self, model: str = "", base_url: str = DEFAULT_URL, language: str = "auto",
                 send_images: bool = False, timeout: float = 600.0, chunk: int = 15,
                 auto_start: bool = True):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.language = language
        self.send_images = send_images     # chỉ bật khi mô hình có thị giác (VL)
        self.timeout = timeout
        self.chunk = min(chunk, CHUNK)     # mô hình nhỏ: chia lô nhỏ hơn để ổn định
        self.auto_start = auto_start       # tự nạp mô hình và bật server LM Studio khi cần

    def _resolve_model(self) -> str:
        if self.model and list_local_models(self.base_url):
            return self.model
        found = find_server(self.base_url)
        if not found and self.auto_start:
            from .lmstudio_control import LMStudioError, ensure_server
            try:
                url = ensure_server(self.model)
            except (LMStudioError, OSError, subprocess.TimeoutExpired) as e:
                raise TitleGenerationError(f"Không tự bật được AI trên máy: {e}") from e
            found = find_server(url)
        if not found:
            raise TitleGenerationError(
                "Không thấy server AI trên máy. Mở LM Studio, nạp (Load) một mô hình, vào Developer "
                "và bấm Start Server (cổng 1235 nếu cổng 1234 đã bị chiếm), rồi thử lại.")
        self.base_url, models = found
        return models[0]

    def _messages(self, briefs, targets, done) -> list[dict]:
        outline = "\n".join(f"- Slide {b.index}: {b.ppt_title or (b.text.splitlines()[0][:80] if b.text else '(không chữ)')}"
                            for b in briefs)
        parts: list[dict] = [{"type": "text", "text": "Dàn ý toàn bài (để hiểu ngữ cảnh):\n" + outline}]
        if done:
            parts.append({"type": "text", "text": "Title đã đặt cho các slide trước (giữ nhất quán, tránh trùng):\n"
                          + "\n".join(f"- Slide {p.index}: {p.title}" for p in done)})
        for b in targets:
            parts.append({"type": "text", "text": b.as_prompt_block()})
            if self.send_images and b.preview and b.low_text:
                data = base64.standard_b64encode(b.preview.read_bytes()).decode("ascii")
                parts.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{data}"}})
        idx = ", ".join(str(b.index) for b in targets)
        parts.append({"type": "text", "text": f"Hãy đặt Title cho các slide: {idx}. Chỉ trả về JSON."})
        system = SYSTEM_PROMPT.format(language=LANG_TEXT.get(self.language, LANG_TEXT["auto"]))
        user_content = parts if any(p["type"] == "image_url" for p in parts) else "\n\n".join(p["text"] for p in parts)
        return [{"role": "system", "content": system}, {"role": "user", "content": user_content}]

    def _post(self, body: dict) -> dict:
        req = urllib.request.Request(self.base_url + "/chat/completions",
                                     data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            if "context" in detail.lower() and ("exceed" in detail.lower() or "overflow" in detail.lower()):
                raise ContextOverflow(detail) from e
            raise TitleGenerationError(f"Server AI trên máy báo lỗi {e.code}: {detail}") from e
        except (urllib.error.URLError, OSError) as e:
            raise TitleGenerationError(
                "Không kết nối được server AI trên máy (LM Studio). Kiểm tra đã Start Server chưa.") from e

    def _call(self, model: str, messages: list[dict]) -> list[dict]:
        body = {
            "model": model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 2500,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "slide_titles", "strict": True, "schema": SCHEMA}},
        }
        data = self._post(body)
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as e:
            raise TitleGenerationError("Phản hồi của server AI không hợp lệ.") from e
        text = text.strip()
        if text.startswith("```"):
            text = text.strip("`").split("\n", 1)[-1]
        start, end = text.find("{"), text.rfind("}")
        try:
            return json.loads(text[start:end + 1])["slides"]
        except (ValueError, KeyError) as e:
            raise TitleGenerationError("AI trên máy trả về không đúng định dạng JSON. "
                                       "Hãy thử mô hình lớn hơn hoặc chạy lại.") from e

    def _generate_batch(self, model, briefs, targets, done) -> list[TitleProposal]:
        """Đề xuất cho một lô; nếu vượt ngữ cảnh thì tự chia đôi lô và thử lại."""
        try:
            raw = self._call(model, self._messages(briefs, targets, done))
        except ContextOverflow:
            if len(targets) == 1:
                raise TitleGenerationError(
                    f"Slide {targets[0].index} quá dài so với giới hạn ngữ cảnh của AI trên máy. "
                    "Hãy tăng Context Length trong LM Studio.") from None
            half = len(targets) // 2
            log.warning("Vượt giới hạn ngữ cảnh, chia lô slide %d–%d làm đôi",
                        targets[0].index, targets[-1].index)
            first = self._generate_batch(model, briefs, targets[:half], done)
            return first + self._generate_batch(model, briefs, targets[half:], [*done, *first])
        log.info("AI trên máy đã đề xuất Title cho slide %d–%d", targets[0].index, targets[-1].index)
        return postprocess(targets, raw)

    def generate(self, briefs: list[SlideBrief]) -> list[TitleProposal]:
        model = self._resolve_model()
        log.info("Dùng AI trên máy: %s tại %s", model, self.base_url)
        results: list[TitleProposal] = []
        for start in range(0, len(briefs), self.chunk):
            targets = briefs[start:start + self.chunk]
            results.extend(self._generate_batch(model, briefs, targets, results))
        # mô hình nhỏ hay tự tin quá mức: giới hạn độ tin cậy để người dùng luôn xem lại slide khó
        final = postprocess(briefs, [p.__dict__ for p in results])
        for p, b in zip(final, briefs):
            # mô hình nhỏ tự chấm điểm lạc quan: không bao giờ vượt 0.9
            p.confidence = min(p.confidence, 0.9)
            if b.low_text and not (self.send_images and b.preview):
                p.confidence = min(p.confidence, 0.6)
        return final
