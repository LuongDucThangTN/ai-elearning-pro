"""Chọn bộ đặt Title theo cấu hình. Mặc định: AI miễn phí chạy trên máy (LM Studio)."""
from __future__ import annotations

from ..infra.config import AppConfig
from .title_generator import HeuristicTitleGenerator, TitleGenerationError


def make_title_generator(cfg: AppConfig):
    if cfg.ai_provider == "local":
        from .local_llm import LocalLLMTitleGenerator
        return LocalLLMTitleGenerator(model=cfg.local_llm_model, base_url=cfg.local_llm_url,
                                      language=cfg.title_language, send_images=cfg.local_llm_vision)
    if cfg.ai_provider == "claude":
        if not cfg.allow_cloud_ai:
            raise TitleGenerationError("API trả phí đang tắt. Hãy dùng AI trên máy (LM Studio).")
        from .title_generator import ClaudeTitleGenerator
        return ClaudeTitleGenerator(model=cfg.llm_model, language=cfg.title_language,
                                    send_images=cfg.send_slide_images, effort=cfg.llm_effort)
    return HeuristicTitleGenerator()
