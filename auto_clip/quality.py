from __future__ import annotations

from pathlib import Path

from .config import WorkflowConfig
from .media import extract_frame, media_summary
from .utils import AutoClipError, list_videos, read_json, safe_stem, write_json


def quality_check_video(config: WorkflowConfig, video: str | Path) -> dict:
    stem = safe_stem(video)
    final_video = config.paths.final_dir / f"{stem}_final.mp4"
    if not final_video.exists():
        raise AutoClipError(f"缺少成片：{final_video}")

    summary = media_summary(final_video)
    first_frame = extract_frame(final_video, config.paths.preview_dir / f"{stem}_首帧.jpg", 0.08)
    assets_file = config.paths.project_dir / f"{stem}.assets.json"
    pip_frames: list[str] = []
    if assets_file.exists():
        assets = read_json(assets_file)
        for index, card in enumerate(assets.get("pip_cards", [])[:4], start=1):
            timestamp = float(card.get("start", 0)) + 0.35
            frame = extract_frame(final_video, config.paths.preview_dir / f"{stem}_画中画{index}.jpg", timestamp)
            pip_frames.append(str(frame))

    fps = round(float(summary.get("fps", 0)))
    checks = {
        "is_1080x1920": summary.get("width") == 1080 and summary.get("height") == 1920,
        "is_30fps": fps == 30,
        "is_bt709": summary.get("color_space") in (None, "", "bt709", "1") or summary.get("color_primaries") == "bt709",
    }
    report = {
        "video": str(final_video),
        "summary": summary,
        "checks": checks,
        "first_frame": str(first_frame),
        "pip_frames": pip_frames,
    }
    write_json(config.paths.preview_dir / f"{stem}_质检报告.json", report)
    return report


def quality_check_batch(config: WorkflowConfig) -> list[dict]:
    return [quality_check_video(config, video) for video in list_videos(config.paths.source_dir)]
