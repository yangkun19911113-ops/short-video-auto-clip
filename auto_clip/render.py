from __future__ import annotations

import shutil
from pathlib import Path

from .ass_render import render_with_ass
from .config import WorkflowConfig
from .utils import AutoClipError, list_videos, run_command, safe_stem


def render_project(config: WorkflowConfig, video: str | Path, *, overwrite: bool = False) -> Path:
    stem = safe_stem(video)
    html_file = config.paths.project_dir / f"{stem}.html"
    assets_file = config.paths.project_dir / f"{stem}.assets.json"
    core_video = config.paths.core_dir / f"{stem}_1080x1920.mp4"
    if not html_file.exists():
        raise AutoClipError(f"缺少 HyperFrames 工程：{html_file}。请先运行 build。")
    if not assets_file.exists():
        raise AutoClipError(f"缺少内容资产：{assets_file}。请先运行 build。")
    if not core_video.exists():
        raise AutoClipError(f"缺少竖屏基础视频：{core_video}。请先运行 build。")

    output = config.paths.final_dir / f"{stem}_final.mp4"
    if output.exists() and not overwrite:
        return output

    entry_file = config.paths.project_dir / "index.html"
    shutil.copyfile(html_file, entry_file)

    command = config.render.get("command", ["npx", "hyperframes", "render"])
    if isinstance(command, str):
        command = command.split()
    args = [*command, str(config.paths.project_dir), "--output", str(output)]
    try:
        run_command(args, cwd=config.paths.project_dir)
    except AutoClipError as exc:
        # HyperFrames requires a local file server, which may be unavailable in
        # restricted environments. Fall back to ffmpeg+ASS so the workflow can
        # still produce a publishable vertical cut.
        print(f"HyperFrames 渲染失败，改用 ASS 回退：{exc}")
        render_with_ass(core_video, assets_file, output)
    return output


def render_batch(config: WorkflowConfig, *, overwrite: bool = False) -> list[Path]:
    return [render_project(config, video, overwrite=overwrite) for video in list_videos(config.paths.source_dir)]


def ensure_render_prerequisites() -> None:
    if shutil.which("npx") is None:
        raise AutoClipError("没有找到 npx。请先安装 Node.js。")
