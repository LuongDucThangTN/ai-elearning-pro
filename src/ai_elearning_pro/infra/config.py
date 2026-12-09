"""Cấu hình ứng dụng (JSON trong %APPDATA%). Không lưu khóa API ở đây."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .paths import app_data_dir, default_workspace, ensure_writable_dir


@dataclass
class AppConfig:
    workspace_dir: str = ""                # trống = tự chọn khi khởi động
    confidence_threshold: float = 0.75     # dưới ngưỡng: bắt buộc người dùng kiểm tra
    ai_provider: str = "local"             # local (LM Studio, miễn phí) | heuristic | claude (trả phí, tắt mặc định)
    local_llm_url: str = "http://localhost:1234/v1"
    local_llm_model: str = ""              # trống = mô hình đầu tiên LM Studio đang nạp
    local_llm_vision: bool = False         # mô hình có thị giác (VL) thì bật để gửi ảnh slide
    allow_cloud_ai: bool = False           # chỉ gửi văn bản ra API trả phí khi người dùng bật
    llm_model: str = "claude-opus-5-5"
    llm_effort: str = "medium"
    title_language: str = "auto"           # auto | vi | en
    send_slide_images: bool = True         # gửi ảnh slide ít chữ cho AI (khi đã bật AI)
    ffmpeg_path: str = "ffmpeg"
    ui_language: str = "vi"
    recent_projects: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: Path | None = None) -> "AppConfig":
        path = path or app_data_dir() / "config.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
            return cls(**known)
        return cls()

    def resolve_workspace(self) -> str:
        """Bảo đảm workspace_dir tồn tại và ghi được; nếu không thì chọn thư mục mặc định khác."""
        if not self.workspace_dir or not ensure_writable_dir(Path(self.workspace_dir)):
            self.workspace_dir = str(default_workspace())
        return self.workspace_dir

    def save(self, path: Path | None = None) -> None:
        path = path or app_data_dir() / "config.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    def add_recent(self, project_dir: str, limit: int = 10) -> None:
        if project_dir in self.recent_projects:
            self.recent_projects.remove(project_dir)
        self.recent_projects.insert(0, project_dir)
        del self.recent_projects[limit:]
