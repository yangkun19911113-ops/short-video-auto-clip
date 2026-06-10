from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys

from .build import build_batch
from .config import load_config
from .media import ffmpeg_executable, media_summary
from .materials import generate_publish_materials
from .publish_backends import archive_root, backend_status
from .publish import generate_publish_doc
from .quality import quality_check_batch
from .render import ensure_render_prerequisites, render_batch
from .transcription import transcribe_batch
from .utils import AutoClipError, list_videos


def _parser(default_command: str | None = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="同款口播短视频自动剪辑系统")
    parser.add_argument("command", nargs="?", default=default_command, choices=["doctor", "check", "transcribe", "build", "render", "qc", "publish", "materials", "run"])
    parser.add_argument("-c", "--config", default="config.json", help="批次配置 JSON 路径")
    parser.add_argument("--overwrite", action="store_true", help="覆盖已存在的中间文件或成片")
    parser.add_argument("--no-transcode", action="store_true", help="build 时复用已生成的核心素材")
    parser.add_argument("--skip-transcribe", action="store_true", help="run 时跳过转录，直接读取已有 JSON")
    return parser


def _doctor() -> int:
    try:
        ffmpeg_path = ffmpeg_executable()
        ffmpeg_ok = True
    except AutoClipError:
        ffmpeg_path = "not found"
        ffmpeg_ok = False
    ffprobe_ok = shutil.which("ffprobe") is not None or importlib.util.find_spec("av") is not None
    checks = [
        ("ffmpeg", ffmpeg_ok, f"用于转码、抽帧：{ffmpeg_path}"),
        ("ffprobe/av", ffprobe_ok, "用于读取视频规格；可安装 ffprobe 或 PyAV"),
        ("npx", shutil.which("npx") is not None, "用于调用 HyperFrames 渲染"),
        ("python-docx", importlib.util.find_spec("docx") is not None, "用于生成发布 Word 文档"),
        ("faster-whisper", importlib.util.find_spec("faster_whisper") is not None, "用于中文语音转文字"),
    ]
    ok = True
    for name, passed, note in checks:
        marker = "OK" if passed else "MISSING"
        print(f"{marker:7} {name:<15} {note}")
        ok = ok and passed
    print(f"OPTION  {'OK' if archive_root().exists() else 'MISSING':<15} {archive_root()} (发布归档目录，可选)")
    for name, info in backend_status().items():
        marker = "OK" if info["exists"] else "MISSING"
        configured_note = "configured" if info["configured"] else "default-path"
        print(f"OPTION  {marker:<15} {name}: {info['path']} ({configured_note})")
    return 0 if ok else 1


def main(argv: list[str] | None = None, *, default_command: str | None = None) -> int:
    parser = _parser(default_command)
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2

    try:
        if args.command == "doctor":
            return _doctor()
        config = load_config(args.config)
        if args.command == "check":
            for video in list_videos(config.paths.source_dir):
                summary = media_summary(video)
                print(f"{video}: {summary['width']}x{summary['height']} {summary['fps']:.2f}fps {summary['duration']:.1f}s")
        elif args.command == "transcribe":
            for path in transcribe_batch(config, overwrite=args.overwrite):
                print(f"转录完成：{path}")
        elif args.command == "build":
            for item in build_batch(config, transcode=not args.no_transcode):
                print(f"工程完成：{item['html']}")
        elif args.command == "render":
            ensure_render_prerequisites()
            for path in render_batch(config, overwrite=args.overwrite):
                print(f"渲染完成：{path}")
        elif args.command == "qc":
            for report in quality_check_batch(config):
                print(f"质检完成：{report['video']} -> {report['first_frame']}")
        elif args.command == "publish":
            print(f"发布文档完成：{generate_publish_doc(config)}")
        elif args.command == "materials":
            for path in generate_publish_materials(config):
                print(f"发布素材完成：{path}")
        elif args.command == "run":
            if not args.skip_transcribe:
                transcribe_batch(config, overwrite=args.overwrite)
            build_batch(config, transcode=not args.no_transcode)
            ensure_render_prerequisites()
            render_batch(config, overwrite=args.overwrite)
            quality_check_batch(config)
            print(f"发布文档完成：{generate_publish_doc(config)}")
            for path in generate_publish_materials(config):
                print(f"发布素材完成：{path}")
        return 0
    except AutoClipError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
