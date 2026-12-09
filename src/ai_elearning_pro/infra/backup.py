"""Sao lưu trước mỗi lần ghi. Không bao giờ xóa bản sao lưu tự động."""
from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

log = logging.getLogger(__name__)


def make_backup(paths: list[Path], backup_root: Path, label: str = "") -> Path:
    """Sao chép các file/thư mục vào backup_root/<thời điểm>[_label]/. Trả về thư mục backup."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    dest = backup_root / (f"{stamp}_{label}" if label else stamp)
    dest.mkdir(parents=True, exist_ok=False)
    for p in paths:
        if not p.exists():
            continue
        target = dest / p.name
        if p.is_dir():
            shutil.copytree(p, target)
        else:
            shutil.copy2(p, target)
    log.info("Đã sao lưu %d mục vào %s", len(paths), dest)
    return dest


def list_backups(backup_root: Path) -> list[Path]:
    if not backup_root.exists():
        return []
    return sorted((p for p in backup_root.iterdir() if p.is_dir()), reverse=True)


def restore_backup(backup_dir: Path, target_dir: Path) -> list[Path]:
    """Khôi phục: sao chép nội dung backup đè lên target_dir. Trước đó tự sao lưu hiện trạng."""
    current = [target_dir / p.name for p in backup_dir.iterdir()]
    make_backup([p for p in current if p.exists()], backup_dir.parent, label="truoc_khoi_phuc")
    restored = []
    for p in backup_dir.iterdir():
        t = target_dir / p.name
        if t.is_dir():
            shutil.rmtree(t)
        if p.is_dir():
            shutil.copytree(p, t)
        else:
            shutil.copy2(p, t)
        restored.append(t)
    log.info("Đã khôi phục %s", backup_dir)
    return restored
