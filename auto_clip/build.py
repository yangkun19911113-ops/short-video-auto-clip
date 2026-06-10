from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

from .config import WorkflowConfig
from .content import build_assets
from .media import media_summary, transcode_vertical
from .transcription import transcript_path
from .utils import AutoClipError, list_videos, read_json, safe_stem, write_json


def _clip_attrs(item: dict, track: int) -> str:
    start = float(item.get("start", 0))
    duration = float(item.get("duration", max(0.1, float(item.get("end", start + 2)) - start)))
    return f'data-start="{start:.3f}" data-duration="{duration:.3f}" data-track-index="{track}"'


def _non_overlapping(items: list[dict], *, gap: float = 0.05) -> list[dict]:
    adjusted: list[dict] = []
    ordered = sorted(items, key=lambda item: float(item.get("start", 0)))
    for index, item in enumerate(ordered):
        current = dict(item)
        start = float(current.get("start", 0))
        duration = float(current.get("duration", max(0.1, float(current.get("end", start + 2)) - start)))
        if index + 1 < len(ordered):
            next_start = float(ordered[index + 1].get("start", start + duration))
            duration = min(duration, max(0.1, next_start - start - gap))
        current["duration"] = duration
        adjusted.append(current)
    return adjusted


def _display_title(title: str) -> str:
    cleaned = re.sub(r"[，,。！？!?；;：:]+", " ", str(title)).strip()
    return cleaned or "内容重点"


def _cover_title_html(title: str, highlight: str) -> str:
    title = _display_title(title)
    escaped = html.escape(title)
    highlight = str(highlight or "").strip()
    if highlight and highlight in title:
        return escaped.replace(html.escape(highlight), f'<span class="cover-highlight">{html.escape(highlight)}</span>', 1)
    parts = title.split()
    if len(parts) >= 2:
        parts[-1] = f'<span class="cover-highlight">{html.escape(parts[-1])}</span>'
        return " ".join(html.escape(part) if not part.startswith("<span") else part for part in parts)
    if len(title) > 4:
        return f"{html.escape(title[:-4])}<span class=\"cover-highlight\">{html.escape(title[-4:])}</span>"
    return escaped


def _caption_html(text: str, keywords: list[str]) -> str:
    text = re.sub(r"\s+", "", str(text)).strip()
    if not text:
        return ""
    escaped = html.escape(text)
    candidates = [word for word in keywords if 2 <= len(str(word)) <= 6 and str(word) in text]
    if candidates:
        key = max(candidates, key=len)
        return escaped.replace(html.escape(key), f'<span class="caption-hot">{html.escape(key)}</span>', 1)
    if len(text) >= 7:
        split = max(2, min(4, len(text) // 3))
        return f"{html.escape(text[:-split])}<span class=\"caption-hot\">{html.escape(text[-split:])}</span>"
    return escaped


def _html_project(media_src: str, assets: dict, style: dict) -> str:
    safe_area = int(style.get("top_safe_area", 120))
    duration = max(1.0, float(assets.get("media_summary", {}).get("duration", 0) or 0))
    cover_title = _cover_title_html(assets["cover"]["title"], assets["cover"].get("highlight", ""))
    keywords = [str(item) for item in assets.get("keyword_tags", [])]
    chapters = _non_overlapping(assets.get("chapters", []))
    pip_cards = _non_overlapping(assets.get("pip_cards", []))
    subtitles = _non_overlapping(
        [
            {
                **item,
                "duration": max(0.1, float(item.get("end", 0)) - float(item.get("start", 0))),
            }
            for item in assets.get("subtitles", [])
        ],
        gap=0.02,
    )
    chapters_html = "\n".join(
        f'    <div id="chapter-{index}" class="chapter" {_clip_attrs(item, 2)}>{html.escape(item.get("title", ""))}</div>'
        for index, item in enumerate(chapters, start=1)
    )
    pip_html = "\n".join(
        f"""    <div id="pip-{index}" class="pip {html.escape(item.get("position", "left"))}" {_clip_attrs(item, 3)}>
      <div class="label">{html.escape(item.get("label", ""))}</div>
      <div class="title">{html.escape(item.get("title", ""))}</div>
      <div class="chain">{"<span>→</span>".join(f'<span class="pill">{html.escape(str(x))}</span>' for x in item.get("chain", []))}</div>
      <div class="note">{html.escape(item.get("note", ""))}</div>
    </div>"""
        for index, item in enumerate(pip_cards, start=1)
    )
    captions_html = "\n".join(
        f'    <div id="caption-{index}" class="caption" {_clip_attrs(item, 4)}>{_caption_html(item.get("text", ""), keywords)}</div>'
        for index, item in enumerate(subtitles, start=1)
    )
    animation_targets = []
    for index, item in enumerate(chapters, start=1):
        animation_targets.append((f"#chapter-{index}", float(item.get("start", 0)) + 0.08, "{ y: 18, opacity: 0, duration: 0.28, ease: 'power2.out' }"))
    for index, item in enumerate(pip_cards, start=1):
        animation_targets.append((f"#pip-{index}", float(item.get("start", 0)) + 0.1, "{ y: 28, opacity: 0, duration: 0.32, ease: 'expo.out' }"))
    for index, item in enumerate(subtitles, start=1):
        animation_targets.append((f"#caption-{index}", float(item.get("start", 0)) + 0.04, "{ y: 12, opacity: 0, duration: 0.16, ease: 'power1.out' }"))
    animation_js = "\n      ".join(
        f"tl.from('{selector}', {vars_js}, {start:.3f});" for selector, start, vars_js in animation_targets
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=1080, initial-scale=1" />
  <title>{html.escape(assets["cover"]["title"])}</title>
  <style>
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; width: 1080px; height: 1920px; overflow: hidden; background: #070706; font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", Inter, Arial, sans-serif; }}
    #stage {{ position: relative; width: 1080px; height: 1920px; color: white; overflow: hidden; background: #070706; }}
    video {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
    .vignette {{ position: absolute; inset: 0; background:
      radial-gradient(circle at 72% 16%, rgba(255,244,224,.18), transparent 34%),
      linear-gradient(90deg, rgba(0,0,0,.66), rgba(0,0,0,.18) 42%, rgba(0,0,0,.30)),
      linear-gradient(180deg, rgba(0,0,0,.28), rgba(0,0,0,0) 38%, rgba(0,0,0,.58)); pointer-events: none; }}
    .top-title {{ position: absolute; top: {safe_area}px; left: 58px; right: 58px; font-family: Didot, "Bodoni 72", Georgia, serif; font-size: 32px; font-weight: 400; letter-spacing: 11px; text-transform: uppercase; color: rgba(255,255,255,.92); text-shadow: 0 5px 18px rgba(0,0,0,.45); }}
    .top-title::after {{ content: "COMMERCIAL EMPOWERMENT"; display: block; margin-top: 10px; font-family: Inter, Arial, sans-serif; font-size: 13px; letter-spacing: 7px; color: rgba(255,255,255,.72); }}
    .cover {{ position: absolute; left: 58px; right: 58px; top: 285px; max-width: 760px; }}
    .cover .sub {{ display: block; width: max-content; padding: 0 0 16px; border-bottom: 2px solid rgba(238,232,216,.82); font-size: 25px; letter-spacing: 9px; color: rgba(255,255,255,.88); text-transform: uppercase; background: transparent; }}
    .cover h1 {{ margin: 58px 0 0; max-width: 760px; font-family: Didot, "Bodoni 72", "Songti SC", "STSong", Georgia, serif; font-size: 91px; line-height: 1.08; font-weight: 400; letter-spacing: 1px; color: rgba(255,255,255,.96); text-shadow: 0 10px 24px rgba(0,0,0,.54); }}
    .cover-highlight {{ color: #f2efa5; font-weight: 700; text-shadow: 0 4px 0 rgba(0,0,0,.38), 0 0 22px rgba(240,232,129,.24); border-bottom: 4px solid rgba(238,232,136,.70); }}
    .cover-copy {{ position: absolute; left: 58px; bottom: 238px; font-family: Didot, "Bodoni 72", Georgia, serif; color: rgba(255,255,255,.86); }}
    .cover-copy .en {{ font-size: 42px; letter-spacing: 4px; line-height: 1.12; }}
    .cover-copy .cn {{ margin-top: 18px; font-family: "Songti SC", "STSong", serif; font-size: 30px; letter-spacing: 8px; color: rgba(255,255,255,.82); }}
    .feature-line {{ position: absolute; left: 58px; right: 58px; bottom: 116px; display: flex; justify-content: space-between; font-size: 18px; letter-spacing: 5px; color: rgba(255,255,255,.68); text-transform: uppercase; }}
    .chapter {{ position: absolute; top: 176px; right: 54px; max-width: 500px; font-size: 34px; line-height: 1.18; font-weight: 900; color: #fff; text-align: right; text-shadow: 0 4px 0 #101010, 0 9px 20px rgba(0,0,0,.42); }}
    .pip {{ position: absolute; top: 740px; width: 560px; min-height: 260px; padding: 28px 30px; border-radius: 8px; background: linear-gradient(180deg, rgba(8,8,8,.62), rgba(8,8,8,.35)); border: 1px solid rgba(255,255,255,.18); box-shadow: 0 20px 58px rgba(0,0,0,.32); backdrop-filter: blur(12px); }}
    .pip.left {{ left: 56px; }}
    .pip.right {{ right: 56px; }}
    .pip .label {{ color: #f2efa5; font-size: 23px; font-weight: 800; letter-spacing: 2px; }}
    .pip .title {{ margin-top: 12px; font-size: 44px; line-height: 1.12; font-weight: 900; text-shadow: 0 4px 0 #101010; }}
    .pip .chain {{ margin-top: 20px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; font-size: 24px; color: rgba(255,255,255,.92); }}
    .pip .pill {{ padding: 8px 12px; border-radius: 12px; background: rgba(255,255,255,.12); }}
    .pip .note {{ margin-top: 18px; font-size: 25px; line-height: 1.32; color: rgba(255,255,255,.82); }}
    .caption {{ position: absolute; left: 54px; right: 54px; bottom: 420px; min-height: 112px; display: flex; align-items: center; justify-content: center; text-align: center; padding: 0 20px; font-size: 62px; line-height: 1.08; font-weight: 900; letter-spacing: 0; color: #fff; font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", Arial, sans-serif; -webkit-text-stroke: 2px rgba(8,8,8,.92); text-shadow: 0 5px 0 #111, 0 12px 24px rgba(0,0,0,.42); }}
    .caption-hot {{ color: #fff35c; -webkit-text-stroke: 2px rgba(8,8,8,.92); text-shadow: 0 5px 0 #111, 0 0 18px rgba(255,238,65,.20); }}
    .tags {{ position: absolute; left: 58px; right: 58px; bottom: 156px; display: flex; gap: 12px; flex-wrap: wrap; opacity: .36; font-size: 18px; letter-spacing: 1px; }}
    .tags span {{ padding: 7px 12px; border: 1px solid rgba(255,255,255,.22); border-radius: 999px; background: rgba(0,0,0,.16); }}
  </style>
</head>
<body>
  <div id="stage" data-composition-id="auto-clip" data-start="0" data-duration="{duration:.3f}" data-width="1080" data-height="1920">
    <video id="video" src="{html.escape(media_src)}" data-start="0" data-duration="{duration:.3f}" data-track-index="0" muted playsinline></video>
    <audio id="audio" src="{html.escape(media_src)}" data-start="0" data-duration="{duration:.3f}" data-track-index="8" data-volume="1"></audio>
    <div class="vignette"></div>
    <div class="top-title">{html.escape(assets["top_title"])}</div>
    <div id="cover" class="cover" data-start="0" data-duration="{min(3.2, duration):.3f}" data-track-index="1">
      <div class="sub">{html.escape(assets["cover"].get("subtitle", ""))}</div>
      <h1>{cover_title}</h1>
    </div>
    <div id="cover-copy" class="cover-copy" data-start="0" data-duration="{min(3.2, duration):.3f}" data-track-index="1">
      <div class="en">LESS IS<br>EVERYTHING.</div>
      <div class="cn">越聚焦，越有力量。</div>
    </div>
    <div class="feature-line" data-start="0" data-duration="{min(3.2, duration):.3f}" data-track-index="1"><span>INVISIBLE</span><span>BREATHABLE</span><span>TIMELESS</span></div>
{chapters_html}
{pip_html}
{captions_html}
    <div class="tags" data-start="0" data-duration="{duration:.3f}" data-track-index="5">{"".join(f"<span>{html.escape(tag)}</span>" for tag in assets.get("keyword_tags", []))}</div>
  </div>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
  <script>
    window.__timelines = window.__timelines || {{}};
    const tl = gsap.timeline({{ paused: true }});
    tl.from('#cover', {{ y: 24, opacity: 0, duration: 0.36, ease: 'power3.out' }}, 0.16);
    {animation_js}
    window.__timelines['auto-clip'] = tl;
  </script>
</body>
</html>
"""


def build_video_project(config: WorkflowConfig, video: str | Path, *, transcode: bool = True) -> dict[str, Path]:
    video_path = Path(video).expanduser()
    stem = safe_stem(video_path)
    transcript_file = transcript_path(config, video_path)
    if not transcript_file.exists():
        raise AutoClipError(f"缺少转录文件：{transcript_file}。请先运行 transcribe。")

    core_video = config.paths.core_dir / f"{stem}_1080x1920.mp4"
    if transcode or not core_video.exists():
        transcode_vertical(video_path, core_video, fps=int(config.style.get("fps", 30)))

    transcript = read_json(transcript_file)
    assets = build_assets(video_path, transcript)
    assets["media_summary"] = media_summary(core_video)
    media_dir = config.paths.project_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)
    render_media = media_dir / core_video.name
    shutil.copyfile(core_video, render_media)
    assets_file = write_json(config.paths.project_dir / f"{stem}.assets.json", assets)
    html_file = config.paths.project_dir / f"{stem}.html"
    html_file.write_text(_html_project(f"media/{render_media.name}", assets, config.style), encoding="utf-8")
    return {"core_video": core_video, "assets": assets_file, "html": html_file}


def build_batch(config: WorkflowConfig, *, transcode: bool = True) -> list[dict[str, Path]]:
    return [build_video_project(config, video, transcode=transcode) for video in list_videos(config.paths.source_dir)]
