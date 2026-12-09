"""Nhận diện môi trường: phiên bản iSpring Suite, PowerPoint, FFmpeg (chỉ đọc)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass

# Các phiên bản đã kiểm chứng thực tế cơ chế ghi Title/Narration (báo cáo Giai đoạn 2-3)
VERIFIED_ISPRING_VERSIONS = {"11.25"}
VERIFIED_PROJECT_VERSIONS = {"9.3"}


@dataclass
class EnvironmentInfo:
    ispring_name: str | None = None
    ispring_version: str | None = None
    powerpoint_version: str | None = None
    ffmpeg: str | None = None

    @property
    def ispring_write_supported(self) -> bool:
        if not self.ispring_version:
            return False
        major_minor = ".".join(self.ispring_version.split(".")[:2])
        return major_minor in VERIFIED_ISPRING_VERSIONS


def _ispring_from_registry() -> tuple[str | None, str | None]:
    import winreg
    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
    ]
    best: tuple[str | None, str | None] = (None, None)
    for hive, path in roots:
        try:
            key = winreg.OpenKey(hive, path)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(key)[0]):
            try:
                sub = winreg.OpenKey(key, winreg.EnumKey(key, i))
                name = winreg.QueryValueEx(sub, "DisplayName")[0]
                if "iSpring Suite" in name:
                    ver = winreg.QueryValueEx(sub, "DisplayVersion")[0]
                    if best[1] is None or ver > best[1]:
                        best = (name, ver)
            except OSError:
                continue
    return best


def _powerpoint_version() -> str | None:
    import winreg
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Office\ClickToRun\Configuration")
        return winreg.QueryValueEx(k, "VersionToReport")[0]
    except OSError:
        return None


def detect_environment(ffmpeg_cmd: str = "ffmpeg") -> EnvironmentInfo:
    env = EnvironmentInfo()
    if sys.platform == "win32":
        env.ispring_name, env.ispring_version = _ispring_from_registry()
        env.powerpoint_version = _powerpoint_version()
    exe = shutil.which(ffmpeg_cmd)
    if exe:
        try:
            out = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=10).stdout
            env.ffmpeg = out.splitlines()[0] if out else exe
        except (OSError, subprocess.TimeoutExpired):
            env.ffmpeg = exe
    return env
