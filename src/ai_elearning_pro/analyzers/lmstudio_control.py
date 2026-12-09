"""Tự bật AI trên máy: dùng công cụ dòng lệnh `lms` đi kèm LM Studio.

Khi server chưa chạy, ứng dụng tự nạp mô hình đã tải và bật server (mặc định cổng 1235),
để người dùng không phải mở LM Studio và bấm Start Server bằng tay.
Không tải gì từ Internet, không tốn phí.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

DEFAULT_PORT = 1235


class LMStudioError(RuntimeError):
    pass


def find_lms() -> str | None:
    """Đường dẫn tới lms.exe (LM Studio CLI), hoặc None nếu không có."""
    candidates: list[Path] = []
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Programs" / "LM Studio" / "resources" / "app" / ".webpack" / "lms.exe")
    home_bin = Path.home() / ".lmstudio" / "bin"
    candidates += [home_bin / "lms.exe", home_bin / "lms"]
    for c in candidates:
        if c.is_file():
            return str(c)
    return shutil.which("lms")


def _run(lms: str, *args: str, timeout: float = 60.0) -> subprocess.CompletedProcess:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    return subprocess.run([lms, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, creationflags=flags)


def _json_list(lms: str, cmd: str) -> list[dict]:
    r = _run(lms, cmd, "--json")
    if r.returncode != 0:
        return []
    try:
        data = json.loads(r.stdout or "[]")
    except ValueError:
        return []
    return data if isinstance(data, list) else []


def pick_model(downloaded: list[dict], preferred: str = "") -> str | None:
    """Chọn mô hình ngôn ngữ (không phải embedding) để nạp; ưu tiên mô hình đã cấu hình."""
    llms = [m for m in downloaded if m.get("type", "llm") == "llm"]
    if not llms:
        return None
    if preferred:
        p = preferred.lower()
        for m in llms:
            keys = [str(m.get(k, "")).lower() for k in ("modelKey", "path", "indexedModelIdentifier")]
            if any(p in k for k in keys if k):
                return m.get("modelKey") or m.get("path")
    m = llms[0]
    return m.get("modelKey") or m.get("path")


def ensure_server(preferred_model: str = "", port: int = DEFAULT_PORT) -> str:
    """Đảm bảo có mô hình được nạp và server đang chạy. Trả về URL của server."""
    lms = find_lms()
    if not lms:
        raise LMStudioError("Không tìm thấy LM Studio (lms.exe). Hãy cài LM Studio miễn phí từ lmstudio.ai.")
    loaded = [m for m in _json_list(lms, "ps") if m.get("type", "llm") == "llm"]
    if not loaded:
        model = pick_model(_json_list(lms, "ls"), preferred_model)
        if not model:
            raise LMStudioError("LM Studio chưa có mô hình nào. Hãy tải một mô hình (ví dụ Qwen2.5 7B Instruct).")
        log.info("Đang nạp mô hình %s vào LM Studio…", model)
        r = _run(lms, "load", model, "--gpu", "max", "--context-length", "8192",
                 "--identifier", preferred_model or model, "-y", timeout=600)
        if r.returncode != 0:
            raise LMStudioError(f"Không nạp được mô hình: {(r.stderr or r.stdout).strip()[:300]}")
    r = _run(lms, "server", "start", "--port", str(port), timeout=120)
    if r.returncode != 0:
        raise LMStudioError(f"Không bật được server: {(r.stderr or r.stdout).strip()[:300]}")
    url = f"http://localhost:{port}/v1"
    log.info("Đã bật AI trên máy tại %s", url)
    return url
