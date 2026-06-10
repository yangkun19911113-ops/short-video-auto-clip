from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .media import ffmpeg_executable
from .utils import ensure_dir, run_command


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _escape(text: str) -> str:
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace("{", "")
        .replace("}", "")
        .replace("\n", r"\N")
    )


def _wrap(text: str, width: int) -> str:
    text = re.sub(r"\s+", "", str(text))
    if not text:
        return ""
    return r"\N".join(text[i : i + width] for i in range(0, len(text), width))


def _caption_override(text: str, keywords: list[str]) -> str:
    text = re.sub(r"\s+", "", str(text))
    if not text:
        return ""
    for word in keywords:
        word = str(word)
        if 2 <= len(word) <= 6 and word in text:
            before, after = text.split(word, 1)
            return _escape(before) + r"{\c&H5CFFFF&}" + _escape(word) + r"{\c&HFFFFFF&}" + _escape(after)
    if len(text) >= 7:
        split = max(2, min(4, len(text) // 3))
        return _escape(text[:-split]) + r"{\c&H5CFFFF&}" + _escape(text[-split:])
    return _escape(text)


def _event(layer: int, start: float, end: float, style: str, text: str) -> str:
    return f"Dialogue: {layer},{_ass_time(start)},{_ass_time(end)},{style},,0,0,0,,{text}"


def write_ass(path: str | Path, assets: dict[str, Any], duration: float) -> Path:
    target = Path(path).expanduser()
    ensure_dir(target.parent)
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Top,Times New Roman,34,&H00F4F1EA,&H000000FF,&HAA000000,&H66000000,0,0,0,0,100,100,8,0,1,1,1,8,48,48,120,1",
        "Style: Cover,Times New Roman,92,&H00F8F6EF,&H000000FF,&HAA000000,&H66000000,0,0,0,0,100,100,1,0,1,2,1,7,64,64,220,1",
        "Style: Gold,PingFang SC,92,&H005CFFFF,&H000000FF,&HAA000000,&H66000000,-1,0,0,0,100,100,0,0,1,4,2,7,64,64,220,1",
        "Style: Chapter,PingFang SC,42,&H00FFFFFF,&H000000FF,&HAA000000,&H77000000,-1,0,0,0,100,100,0,0,1,4,2,8,70,70,180,1",
        "Style: Caption,PingFang SC,66,&H00FFFFFF,&H000000FF,&H00101010,&H99000000,-1,0,0,0,100,100,0,0,1,4,4,2,54,54,420,1",
        "Style: CardText,PingFang SC,34,&H00FFFFFF,&H000000FF,&H99000000,&H66000000,-1,0,0,0,100,100,0,0,1,3,1,7,0,0,0,1",
        "Style: CardSmall,PingFang SC,24,&H005CFFFF,&H000000FF,&H99000000,&H66000000,-1,0,0,0,100,100,2,0,1,1,0,7,0,0,0,1",
        "Style: Tag,PingFang SC,23,&H88FFFFFF,&H000000FF,&HAA000000,&H66000000,0,0,0,0,100,100,0,0,1,1,0,1,58,58,120,1",
        "Style: Box,PingFang SC,20,&H55202020,&H000000FF,&H55202020,&H55202020,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    top_title = _escape(assets.get("top_title", "AI美学升级报告"))
    lines.append(_event(1, 0, duration, "Top", r"{\pos(540,148)}" + top_title))

    cover = assets.get("cover", {})
    title = _escape(_wrap(cover.get("title", "内容重点"), 8))
    lines.append(_event(3, 0, 3.2, "Cover", r"{\fad(120,180)\pos(64,280)}" + title))
    subtitle = _escape(cover.get("subtitle", "真实案例拆解"))
    lines.append(_event(3, 0, 3.2, "Chapter", r"{\fad(120,160)\pos(74,218)}" + subtitle))
    lines.append(_event(2, 0, 3.2, "Top", r"{\fad(120,180)\pos(58,138)}LESS IS EVERYTHING"))

    for chapter in assets.get("chapters", []):
        start = float(chapter.get("start", 0))
        end = start + float(chapter.get("duration", 4))
        title = _escape(_wrap(chapter.get("title", ""), 14))
        if title:
            lines.append(_event(2, start, end, "Chapter", r"{\fad(120,140)\pos(540,210)}" + title))

    for idx, card in enumerate(assets.get("pip_cards", []), start=1):
        start = float(card.get("start", 0))
        end = start + float(card.get("duration", 5))
        left = 70 if card.get("position") == "left" else 450
        top = 730 if idx % 2 else 690
        box = rf"{{\p1\an7\pos({left},{top})\fad(120,140)\c&H202020&\alpha&H35&}}m 0 0 l 560 0 l 560 310 l 0 310"
        lines.append(_event(1, start, end, "Box", box))
        label = _escape(card.get("label", f"信息节点 {idx:02d}"))
        title = _escape(_wrap(card.get("title", ""), 11))
        chain = _escape(" → ".join(card.get("chain", [])[:4]))
        note = _escape(_wrap(card.get("note", ""), 16))
        lines.append(_event(4, start + 0.05, end, "CardSmall", rf"{{\fad(140,140)\pos({left + 28},{top + 26})}}" + label))
        lines.append(_event(4, start + 0.1, end, "CardText", rf"{{\fad(140,140)\fs40\pos({left + 28},{top + 70})}}" + title))
        lines.append(_event(4, start + 0.15, end, "CardText", rf"{{\fad(140,140)\fs25\pos({left + 28},{top + 170})}}" + chain))
        lines.append(_event(4, start + 0.2, end, "CardText", rf"{{\fad(140,140)\fs25\pos({left + 28},{top + 220})}}" + note))

    keywords = [str(item) for item in assets.get("keyword_tags", [])]
    for sub in assets.get("subtitles", []):
        text = _caption_override(sub.get("text", ""), keywords)
        if text:
            lines.append(_event(5, float(sub.get("start", 0)), float(sub.get("end", 0)), "Caption", text))

    tags = "  ".join(f"#{tag}" for tag in assets.get("keyword_tags", [])[:4])
    if tags:
        lines.append(_event(1, 3.5, duration, "Tag", r"{\pos(58,1785)}" + _escape(tags)))

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def render_with_ass(source_video: str | Path, assets_file: str | Path, output_video: str | Path) -> Path:
    source = Path(source_video).expanduser()
    assets_path = Path(assets_file).expanduser()
    output = Path(output_video).expanduser()
    ensure_dir(output.parent)
    assets = json.loads(assets_path.read_text(encoding="utf-8"))
    duration = float(assets.get("media_summary", {}).get("duration") or 0) or 60.0
    ass_path = output.with_suffix(".ass")
    write_ass(ass_path, assets, duration)
    escaped_ass = str(ass_path).replace("\\", "\\\\").replace(":", "\\:")
    run_command(
        [
            ffmpeg_executable(),
            "-y",
            "-i",
            str(source),
            "-vf",
            f"subtitles='{escaped_ass}'",
            "-map",
            "0:v:0",
            "-map",
            "0:a:0?",
            "-c:v",
            "libx264",
            "-crf",
            "22",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(output),
        ]
    )
    return output
