from __future__ import annotations

import json
import shutil
from fractions import Fraction
from pathlib import Path
from typing import Any

from .utils import AutoClipError, run_command


def ffmpeg_executable() -> str:
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise AutoClipError("找不到 ffmpeg。请安装 ffmpeg，或安装 Python 包 imageio-ffmpeg。") from exc


def ffprobe(path: str | Path) -> dict[str, Any]:
    system_ffprobe = shutil.which("ffprobe")
    if not system_ffprobe:
        raise AutoClipError("找不到 ffprobe。当前流程会改用 PyAV 读取视频规格。")
    completed = run_command(
        [
            system_ffprobe,
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(Path(path).expanduser()),
        ]
    )
    return json.loads(completed.stdout)


def video_stream(info: dict[str, Any]) -> dict[str, Any]:
    for stream in info.get("streams", []):
        if stream.get("codec_type") == "video":
            return stream
    raise AutoClipError("视频中没有找到 video stream")


def media_summary(path: str | Path) -> dict[str, Any]:
    path = Path(path).expanduser()
    try:
        import av

        container = av.open(str(path))
        stream = next((s for s in container.streams if s.type == "video"), None)
        if stream is None:
            raise AutoClipError("视频中没有找到 video stream")
        fps_value = float(stream.average_rate or stream.base_rate or 0)
        duration = float(container.duration / 1_000_000) if container.duration else 0.0
        audio_stream = next((s for s in container.streams if s.type == "audio"), None)
        return {
            "path": str(path),
            "width": int(stream.codec_context.width or 0),
            "height": int(stream.codec_context.height or 0),
            "fps": fps_value,
            "duration": duration,
            "color_space": str(getattr(stream.codec_context, "colorspace", None) or ""),
            "color_transfer": None,
            "color_primaries": None,
            "has_audio": audio_stream is not None,
        }
    except ImportError:
        pass

    info = ffprobe(path)
    stream_info = video_stream(info)
    duration = stream_info.get("duration") or info.get("format", {}).get("duration")
    fps = stream_info.get("r_frame_rate", "0/1")
    try:
        fps_value = float(Fraction(fps))
    except (ValueError, ZeroDivisionError):
        fps_value = 0.0
    return {
        "path": str(path),
        "width": int(stream_info.get("width", 0)),
        "height": int(stream_info.get("height", 0)),
        "fps": fps_value,
        "duration": float(duration or 0),
        "color_space": stream_info.get("color_space"),
        "color_transfer": stream_info.get("color_transfer"),
        "color_primaries": stream_info.get("color_primaries"),
        "has_audio": any(s.get("codec_type") == "audio" for s in info.get("streams", [])),
    }


def transcode_vertical(source: str | Path, target: str | Path, fps: int = 30) -> Path:
    source_path = Path(source).expanduser()
    target_path = Path(target).expanduser()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    filter_complex = (
        "[0:v]split=2[main][bg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,gblur=sigma=32,eq=brightness=-0.06:saturation=0.88[bgv];"
        "[main]scale=1080:1920:force_original_aspect_ratio=decrease[fgv];"
        "[bgv][fgv]overlay=(W-w)/2:(H-h)/2,fps="
        f"{fps},format=yuv420p[v]"
    )
    run_command(
        [
            ffmpeg_executable(),
            "-y",
            "-i",
            str(source_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "[v]",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "medium",
            "-r",
            str(fps),
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(target_path),
        ]
    )
    return target_path


def extract_frame(video: str | Path, target: str | Path, timestamp: float = 0.1) -> Path:
    target_path = Path(target).expanduser()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    run_command(
        [
            ffmpeg_executable(),
            "-y",
            "-ss",
            f"{max(timestamp, 0):.3f}",
            "-i",
            str(Path(video).expanduser()),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(target_path),
        ]
    )
    return target_path
