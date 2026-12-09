"""AI đề xuất Title (Slide Properties iSpring) cho từng slide.

- ClaudeTitleGenerator: gửi văn bản slide (và ảnh slide ít chữ, nếu bật) lên Claude API,
  nhận JSON có cấu trúc. Chỉ chạy khi người dùng đã cho phép trong Cài đặt.
- HeuristicTitleGenerator: không dùng mạng, lấy tiêu đề PowerPoint / dòng đầu, độ tin cậy thấp.
Mọi kết quả đều qua hậu kiểm (thiếu slide, trùng lặp, quá dài) trước khi đưa vào bảng duyệt.
"""
from __future__ import annotations

import base64
import json
import logging
from collections import Counter
from dataclasses import dataclass, field

from .slide_analyzer import SlideBrief

log = logging.getLogger(__name__)

MAX_LEN = 80
CHUNK = 40


@dataclass
class TitleProposal:
    index: int
    title: str
    confidence: float
    reason: str
    warnings: list[str] = field(default_factory=list)


SYSTEM_PROMPT = """Bạn là chuyên gia thiết kế bài giảng e-learning. Nhiệm vụ: đặt Title cho từng slide \
để hiển thị trong mục lục (Outline) của trình phát iSpring Suite.

Yêu cầu với mỗi Title:
- Ngắn gọn (thường 2–8 từ, tối đa 80 ký tự), chính xác, phản ánh đúng nội dung chính của slide.
- Chỉ dựa trên nội dung slide (chữ, bảng, ảnh, Speaker Notes) và ngữ cảnh slide liền trước/sau; \
không suy diễn thông tin không có trong slide.
- Không đặt tên chung chung như "Slide 5", "Nội dung", "Tiếp theo" nếu slide có nội dung cụ thể hơn.
- Nhất quán trong toàn bài (cùng văn phong, cách viết hoa, cùng ngôn ngữ).
- Tránh trùng lặp máy móc: nếu hai slide cùng chủ đề, phân biệt bằng nội dung cụ thể \
(ví dụ "Tái chế: khái niệm", "Tái chế: ví dụ").
- Không thêm số thứ tự slide, không thêm dấu chấm cuối câu.
- Ngôn ngữ của Title: {language}.

Với mỗi slide, cho biết độ tin cậy (0–1): thấp khi slide gần như không có chữ, chỉ có ảnh \
không rõ nội dung, hoặc nội dung mơ hồ. Trường "reason": một câu ngắn, BẮT BUỘC viết bằng tiếng Việt \
(không dùng tiếng Trung hay ngôn ngữ khác).
Trả về đúng một mục cho mỗi slide được yêu cầu."""

SCHEMA = {
    "type": "object",
    "properties": {
        "slides": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "title": {"type": "string"},
                    "confidence": {"type": "number"},
                    "reason": {"type": "string"},
                },
                "required": ["index", "title", "confidence", "reason"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["slides"],
    "additionalProperties": False,
}

LANG_TEXT = {
    "auto": "cùng ngôn ngữ chính của nội dung bài giảng",
    "vi": "tiếng Việt",
    "en": "tiếng Anh",
}


class TitleGenerationError(Exception):
    pass


import re as _re

_CJK = _re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af]")


def postprocess(briefs: list[SlideBrief], raw: list[dict]) -> list[TitleProposal]:
    by_idx: dict[int, dict] = {}
    for r in raw:
        i = int(r.get("index", -1))
        if i not in by_idx:
            by_idx[i] = r
    out = []
    for b in briefs:
        r = by_idx.get(b.index)
        if r is None:
            out.append(TitleProposal(b.index, b.ppt_title or "", 0.0, "AI không trả về Title cho slide này",
                                     ["thiếu đề xuất"]))
            continue
        title = " ".join(str(r.get("title", "")).split()).rstrip(".")
        conf = max(0.0, min(1.0, float(r.get("confidence", 0))))
        p = TitleProposal(b.index, title, conf, str(r.get("reason", "")).strip())
        if not title:
            p.warnings.append("Title rỗng")
            p.confidence = 0.0
        if _CJK.search(title):
            p.warnings.append("có chữ Hán/Nhật/Hàn lạ")
            p.confidence = min(p.confidence, 0.3)
        if _CJK.search(p.reason):
            p.reason = "(AI trả lý do bằng ngôn ngữ khác, đã ẩn)"
        if len(title) > MAX_LEN:
            p.warnings.append(f"dài {len(title)} ký tự")
            p.confidence = min(p.confidence, 0.5)
        out.append(p)
    counts = Counter(p.title.casefold() for p in out if p.title)
    for p in out:
        if p.title and counts[p.title.casefold()] > 1:
            p.warnings.append("trùng với slide khác")
            p.confidence = min(p.confidence, 0.6)
    return out


class HeuristicTitleGenerator:
    """Không cần mạng. Dùng khi chưa bật AI: chỉ là gợi ý ban đầu, độ tin cậy thấp."""
    name = "heuristic"

    def generate(self, briefs: list[SlideBrief]) -> list[TitleProposal]:
        raw = []
        for b in briefs:
            if b.ppt_title:
                raw.append({"index": b.index, "title": b.ppt_title[:MAX_LEN], "confidence": 0.5,
                            "reason": "Lấy từ tiêu đề PowerPoint (không dùng AI)"})
            elif b.text:
                first = b.text.splitlines()[0][:MAX_LEN]
                raw.append({"index": b.index, "title": first, "confidence": 0.3,
                            "reason": "Lấy dòng chữ đầu tiên của slide (không dùng AI)"})
            else:
                raw.append({"index": b.index, "title": f"Slide {b.index}", "confidence": 0.05,
                            "reason": "Slide không có chữ"})
        return postprocess(briefs, raw)


class ClaudeTitleGenerator:
    name = "claude"

    def __init__(self, model: str = "claude-opus-5-5", language: str = "auto",
                 send_images: bool = True, effort: str = "medium", client=None):
        import anthropic
        self.anthropic = anthropic
        self.client = client or anthropic.Anthropic()
        self.model = model
        self.language = language
        self.send_images = send_images
        self.effort = effort
        self.usage = {"input_tokens": 0, "output_tokens": 0}

    def _content(self, briefs: list[SlideBrief], targets: list[SlideBrief], done: list[TitleProposal]) -> list[dict]:
        outline = "\n".join(f"- Slide {b.index}: {b.ppt_title or (b.text.splitlines()[0][:80] if b.text else '(không chữ)')}"
                            for b in briefs)
        blocks: list[dict] = [{"type": "text", "text": "Dàn ý toàn bài (để hiểu ngữ cảnh):\n" + outline}]
        if done:
            blocks.append({"type": "text", "text": "Title đã đặt cho các slide trước (giữ nhất quán, tránh trùng):\n"
                           + "\n".join(f"- Slide {p.index}: {p.title}" for p in done)})
        for b in targets:
            blocks.append({"type": "text", "text": b.as_prompt_block()})
            if self.send_images and b.preview and b.low_text:
                blocks.append({"type": "image", "source": {
                    "type": "base64", "media_type": "image/png",
                    "data": base64.standard_b64encode(b.preview.read_bytes()).decode("ascii")}})
        idx = ", ".join(str(b.index) for b in targets)
        blocks.append({"type": "text", "text": f"Hãy đặt Title cho các slide: {idx}."})
        return blocks

    def _call(self, content: list[dict]) -> list[dict]:
        a = self.anthropic
        try:
            resp = self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
                output_config={"effort": self.effort,
                               "format": {"type": "json_schema", "schema": SCHEMA}},
                system=SYSTEM_PROMPT.format(language=LANG_TEXT.get(self.language, LANG_TEXT["auto"])),
                messages=[{"role": "user", "content": content}],
            )
        except a.AuthenticationError as e:
            raise TitleGenerationError("Chưa có hoặc sai khóa API Anthropic. Hãy đặt biến môi trường "
                                       "ANTHROPIC_API_KEY rồi khởi động lại ứng dụng.") from e
        except a.PermissionDeniedError as e:
            raise TitleGenerationError(f"Khóa API không có quyền dùng mô hình {self.model}.") from e
        except a.RateLimitError as e:
            raise TitleGenerationError("API đang giới hạn tốc độ. Hãy thử lại sau ít phút.") from e
        except a.APIConnectionError as e:
            raise TitleGenerationError("Không kết nối được tới Anthropic API. Kiểm tra mạng.") from e
        except a.APIStatusError as e:
            raise TitleGenerationError(f"Lỗi API ({e.status_code}): {e.message}") from e
        self.usage["input_tokens"] += resp.usage.input_tokens
        self.usage["output_tokens"] += resp.usage.output_tokens
        if resp.stop_reason == "refusal":
            raise TitleGenerationError("Mô hình từ chối xử lý nội dung này.")
        if resp.stop_reason == "max_tokens":
            raise TitleGenerationError("Phản hồi bị cắt do quá dài.")
        text = next((b.text for b in resp.content if b.type == "text"), "")
        try:
            return json.loads(text)["slides"]
        except (json.JSONDecodeError, KeyError) as e:
            raise TitleGenerationError("Phản hồi của AI không đúng định dạng JSON mong đợi.") from e

    def generate(self, briefs: list[SlideBrief]) -> list[TitleProposal]:
        results: list[TitleProposal] = []
        for start in range(0, len(briefs), CHUNK):
            targets = briefs[start:start + CHUNK]
            raw = self._call(self._content(briefs, targets, results))
            results.extend(postprocess(targets, raw))
            log.info("AI đã đề xuất Title cho slide %d–%d", targets[0].index, targets[-1].index)
        log.info("Token đã dùng: vào %(input_tokens)d, ra %(output_tokens)d", self.usage)
        return postprocess(briefs, [p.__dict__ for p in results])
