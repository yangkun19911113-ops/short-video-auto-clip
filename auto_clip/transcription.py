from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from .config import WorkflowConfig
from .media import media_summary
from .text_correction import correct_segments, hotwords, initial_prompt
from .utils import AutoClipError, list_videos, safe_stem, write_json


def transcript_path(config: WorkflowConfig, video: str | Path) -> Path:
    return config.paths.transcript_dir / f"{safe_stem(video)}.json"


def _local_model_path(model_name: str) -> str:
    model = str(model_name or "small")
    if "/" in model or Path(model).expanduser().exists():
        return model
    cache_root = Path.home() / ".cache/huggingface/hub" / f"models--Systran--faster-whisper-{model}"
    snapshots = cache_root / "snapshots"
    if snapshots.exists():
        for candidate in sorted(snapshots.iterdir(), reverse=True):
            if (candidate / "model.bin").exists():
                return str(candidate)
    return model


def transcribe_video(config: WorkflowConfig, video: str | Path, *, overwrite: bool = False) -> Path:
    target = transcript_path(config, video)
    if target.exists() and not overwrite:
        return target

    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise AutoClipError(
            "缺少 faster-whisper。请先安装依赖：pip install faster-whisper，"
            "或者把同名转录 JSON 放到输出目录的「转录字幕」文件夹。"
        ) from exc

    settings = config.transcribe
    model_name = settings.get("model", "small")
    model_ref = _local_model_path(model_name) if settings.get("local_files_only", True) else str(model_name)
    model = WhisperModel(
        model_ref,
        device=settings.get("device", "cpu"),
        compute_type=settings.get("compute_type", "int8"),
        local_files_only=bool(settings.get("local_files_only", True)),
    )
    segments, info = model.transcribe(
        str(Path(video).expanduser()),
        language=settings.get("language", "zh"),
        beam_size=int(settings.get("beam_size", 5)),
        best_of=int(settings.get("best_of", 5)),
        condition_on_previous_text=bool(settings.get("condition_on_previous_text", True)),
        initial_prompt=initial_prompt(settings),
        hotwords=hotwords(settings),
        vad_filter=True,
        vad_parameters=settings.get("vad_parameters"),
        word_timestamps=bool(settings.get("word_timestamps", False)),
    )
    payload_segments: list[dict[str, Any]] = []
    for index, segment in enumerate(segments):
        text = segment.text.strip()
        if not text:
            continue
        words = []
        if getattr(segment, "words", None):
            words = [
                {
                    "start": round(float(word.start), 3),
                    "end": round(float(word.end), 3),
                    "word": word.word,
                    "probability": round(float(word.probability), 4),
                }
                for word in segment.words
            ]
        payload_segments.append(
            {
                "id": index,
                "start": round(float(segment.start), 3),
                "end": round(float(segment.end), 3),
                "text": text,
                "avg_logprob": round(float(getattr(segment, "avg_logprob", 0.0) or 0.0), 4),
                "no_speech_prob": round(float(getattr(segment, "no_speech_prob", 0.0) or 0.0), 4),
                "words": words,
            }
        )

    corrected_segments = correct_segments(payload_segments)

    payload = {
        "source_video": str(Path(video).expanduser()),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": model_name,
        "model_ref": model_ref,
        "language": getattr(info, "language", settings.get("language", "zh")),
        "duration": media_summary(video).get("duration", 0),
        "raw_full_text": "".join(item["text"] for item in payload_segments),
        "full_text": "".join(item["text"] for item in corrected_segments),
        "segments": corrected_segments,
        "correction": {
            "enabled": True,
            "method": "whisper hotwords + domain phrase corrections",
        },
    }
    return write_json(target, payload)


def transcribe_batch(config: WorkflowConfig, *, overwrite: bool = False) -> list[Path]:
    return [transcribe_video(config, video, overwrite=overwrite) for video in list_videos(config.paths.source_dir)]
