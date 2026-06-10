from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Iterable


VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".avi", ".mkv"}


class AutoClipError(RuntimeError):
    """Raised when a workflow step cannot continue safely."""


def ensure_dir(path: str | Path) -> Path:
    target = Path(path).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    return target


def read_json(path: str | Path) -> dict[str, Any]:
    with Path(path).expanduser().open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str | Path, payload: dict[str, Any] | list[Any]) -> Path:
    target = Path(path).expanduser()
    ensure_dir(target.parent)
    with target.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return target


def run_command(args: Iterable[str], *, cwd: str | Path | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [str(arg) for arg in args]
    try:
        completed = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
    except FileNotFoundError as exc:
        raise AutoClipError(f"找不到命令：{cmd[0]}。请先安装它，或确认它在 PATH 里。") from exc
    if completed.returncode != 0:
        joined = " ".join(cmd)
        raise AutoClipError(
            f"命令执行失败：{joined}\n\nSTDOUT:\n{completed.stdout}\n\nSTDERR:\n{completed.stderr}"
        )
    return completed


def list_videos(source: str | Path) -> list[Path]:
    source_path = Path(source).expanduser()
    if source_path.is_file():
        if source_path.suffix.lower() not in VIDEO_EXTENSIONS:
            raise AutoClipError(f"输入文件不是支持的视频格式：{source_path}")
        return [source_path]
    if not source_path.exists():
        raise AutoClipError(f"输入目录不存在：{source_path}")
    videos = sorted(p for p in source_path.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS)
    if not videos:
        raise AutoClipError(f"没有在输入目录找到视频：{source_path}")
    return videos


def safe_stem(path: str | Path) -> str:
    stem = Path(path).stem.strip()
    stem = re.sub(r"[^\w\u4e00-\u9fff.-]+", "_", stem)
    return stem or "video"


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def seconds(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def split_sentences(text: str) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    if not normalized:
        return []
    parts = re.split(r"(?<=[。！？!?；;])\s*|(?<=，)\s+", normalized)
    return [p.strip(" ，。！？!?；;") for p in parts if len(p.strip()) >= 4]


def compact_text(text: str, limit: int) -> str:
    text = re.sub(r"\s+", "", text).strip("，。！？!?；;：: ")
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"
