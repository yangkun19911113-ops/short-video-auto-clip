from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .utils import ensure_dir, read_json


@dataclass(frozen=True)
class WorkflowPaths:
    source_dir: Path
    output_dir: Path
    final_dir: Path
    transcript_dir: Path
    preview_dir: Path
    project_dir: Path
    core_dir: Path


@dataclass(frozen=True)
class WorkflowConfig:
    raw: dict[str, Any]
    config_path: Path
    paths: WorkflowPaths

    @property
    def style(self) -> dict[str, Any]:
        return self.raw.get("style", {})

    @property
    def transcribe(self) -> dict[str, Any]:
        return self.raw.get("transcribe", {})

    @property
    def publish_doc(self) -> dict[str, Any]:
        return self.raw.get("publish_doc", {})

    @property
    def render(self) -> dict[str, Any]:
        return self.raw.get("render", {})


def load_config(path: str | Path) -> WorkflowConfig:
    config_path = Path(path).expanduser().resolve()
    raw = read_json(config_path)
    source_dir = Path(raw["source_dir"]).expanduser()
    output_dir = Path(raw["output_dir"]).expanduser()
    paths = WorkflowPaths(
        source_dir=source_dir,
        output_dir=ensure_dir(output_dir),
        final_dir=ensure_dir(output_dir / "剪好的"),
        transcript_dir=ensure_dir(output_dir / "转录字幕"),
        preview_dir=ensure_dir(output_dir / "预览图"),
        project_dir=ensure_dir(output_dir / "工程"),
        core_dir=ensure_dir(output_dir / "核心素材"),
    )
    return WorkflowConfig(raw=raw, config_path=config_path, paths=paths)
