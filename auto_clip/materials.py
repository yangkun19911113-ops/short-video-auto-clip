from __future__ import annotations

import shutil
from pathlib import Path

from .config import WorkflowConfig
from .publish_backends import backend_paths, backend_status
from .utils import AutoClipError, list_videos, read_json, safe_stem, write_json


def _publish_payload(config: WorkflowConfig, video: Path) -> tuple[Path, Path, dict]:
    stem = safe_stem(video)
    final_video = config.paths.final_dir / f"{stem}_final.mp4"
    assets_file = config.paths.project_dir / f"{stem}.assets.json"
    if not final_video.exists():
        raise AutoClipError(f"缺少成片：{final_video}。请先运行 render/qc。")
    if not assets_file.exists():
        raise AutoClipError(f"缺少内容资产：{assets_file}。请先运行 build。")
    return final_video, config.paths.preview_dir / f"{stem}_首帧.jpg", read_json(assets_file)


def generate_publish_materials(config: WorkflowConfig) -> list[Path]:
    package_root = config.paths.output_dir / "发布素材包"
    package_root.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    statuses = backend_status()
    path_map = backend_paths()
    skill_status = {name: item["exists"] for name, item in statuses.items()}

    for video in list_videos(config.paths.source_dir):
        stem = safe_stem(video)
        final_video, cover, assets = _publish_payload(config, video)
        publish = assets.get("publish", {})
        hashtags = [str(tag).strip() for tag in publish.get("hashtags", []) if str(tag).strip()]
        topics = [tag[1:] if tag.startswith("#") else tag for tag in hashtags]
        title = str(publish.get("title", "")).strip()
        copy_text = str(publish.get("copy", "")).strip()
        caption = "\n".join(part for part in [title, copy_text, " ".join(hashtags)] if part)

        item_dir = package_root / stem
        item_dir.mkdir(parents=True, exist_ok=True)
        copied_video = item_dir / final_video.name
        shutil.copyfile(final_video, copied_video)
        copied_cover = None
        if cover.exists():
            copied_cover = item_dir / cover.name
            shutil.copyfile(cover, copied_cover)

        douyin_material = {
            "video": str(copied_video),
            "cover": str(copied_cover) if copied_cover else "",
            "title": title,
            "desc": caption,
            "topics": topics,
            "no_components": True,
        }
        written.append(write_json(item_dir / "douyin_material.json", douyin_material))
        (item_dir / "kuaishou_caption.txt").write_text(caption + "\n", encoding="utf-8")
        written.append(item_dir / "kuaishou_caption.txt")
        channels_command = [
            str(path_map["wechat-channels-assistant"] / "scripts" / "channels_local.sh"),
            "backend-publish",
            "--video",
            str(copied_video),
            "--title",
            title,
            "--description",
            copy_text,
        ]
        for topic in topics:
            channels_command.extend(["--topic", topic])
        if copied_cover:
            channels_command.extend(["--cover", str(copied_cover)])
        channels_command.extend(["--output-dir", str(item_dir / "channels_output")])
        (item_dir / "wechat_channels_command.txt").write_text(" ".join(f'"{x}"' if " " in x else x for x in channels_command) + "\n", encoding="utf-8")
        written.append(item_dir / "wechat_channels_command.txt")
        written.append(
            write_json(
                item_dir / "publish_preflight.json",
                {
                    "video": str(copied_video),
                    "cover": str(copied_cover) if copied_cover else "",
                    "title": title,
                    "caption": caption,
                    "topics": topics,
                    "skill_status": skill_status,
                    "backend_status": statuses,
                    "ready_for_dry_run": all(skill_status.values()),
                },
            )
        )

    return written
