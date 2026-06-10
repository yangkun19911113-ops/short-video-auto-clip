from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .utils import read_json


DEFAULT_ARCHIVE_ROOT = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/短视频自动发布归档"
DEFAULT_BACKEND_PATHS = {
    "short-video-publish-pipeline": Path.home() / ".codex/skills/short-video-publish-pipeline",
    "douyin-creator-backend": Path.home() / ".codex/skills/douyin-creator-backend",
    "kuaishou-cp-backend": Path.home() / ".codex/skills/kuaishou-cp-backend",
    "wechat-channels-assistant": Path.home() / ".codex/skills/wechat-channels-assistant",
    "xiaohongshu-creator-automation": Path.home() / ".codex/skills/xiaohongshu-creator-automation",
}


def _candidate_config_paths() -> list[Path]:
    paths: list[Path] = []
    env_path = os.environ.get("AUTO_CLIP_PUBLISH_BACKENDS")
    if env_path:
        paths.append(Path(env_path).expanduser())

    cwd = Path.cwd()
    paths.append(cwd / "publish_backends.json")

    codex_home = os.environ.get("CODEX_HOME")
    if codex_home:
        paths.append(Path(codex_home).expanduser() / "automations" / "automation-3" / "publish_backends.json")
        paths.append(Path(codex_home).expanduser() / "publish_backends.json")

    deduped: list[Path] = []
    seen: set[Path] = set()
    for path in paths:
        resolved = path.expanduser()
        if resolved not in seen:
            seen.add(resolved)
            deduped.append(resolved)
    return deduped


def load_publish_backend_config() -> dict[str, Any]:
    merged: dict[str, Any] = {"backends": {}}
    loaded_from: list[str] = []
    for path in _candidate_config_paths():
        if not path.exists():
            continue
        payload = read_json(path)
        loaded_from.append(str(path))
        if isinstance(payload.get("archive_root"), str) and payload.get("archive_root", "").strip():
            merged["archive_root"] = payload["archive_root"].strip()
        backends = payload.get("backends", {})
        if isinstance(backends, dict):
            merged["backends"].update({key: value for key, value in backends.items() if isinstance(value, str)})
    merged["loaded_from"] = loaded_from
    return merged


def archive_root() -> Path:
    config = load_publish_backend_config()
    configured = str(config.get("archive_root", "")).strip()
    return Path(configured).expanduser() if configured else DEFAULT_ARCHIVE_ROOT


def backend_paths() -> dict[str, Path]:
    config = load_publish_backend_config()
    configured = config.get("backends", {})
    resolved: dict[str, Path] = {}
    for name, default_path in DEFAULT_BACKEND_PATHS.items():
        custom = str(configured.get(name, "")).strip()
        resolved[name] = Path(custom).expanduser() if custom else default_path
    return resolved


def backend_status() -> dict[str, dict[str, Any]]:
    config = load_publish_backend_config()
    loaded_from = config.get("loaded_from", [])
    statuses: dict[str, dict[str, Any]] = {}
    for name, path in backend_paths().items():
        statuses[name] = {
            "path": str(path),
            "exists": path.exists(),
            "configured": str(config.get("backends", {}).get(name, "")).strip() != "",
            "config_sources": loaded_from,
        }
    return statuses
