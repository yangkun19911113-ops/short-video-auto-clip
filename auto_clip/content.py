from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any

from .utils import clamp, compact_text, seconds, split_sentences


STOP_WORDS = {
    "这个",
    "那个",
    "就是",
    "然后",
    "因为",
    "所以",
    "如果",
    "我们",
    "你们",
    "他们",
    "一个",
    "一种",
    "可以",
    "需要",
    "不是",
    "没有",
    "其实",
    "今天",
    "视频",
    "客户",
}


def extract_keywords(text: str, limit: int = 8) -> list[str]:
    candidates = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,8}", text)
    cleaned: list[str] = []
    for word in candidates:
        if word in STOP_WORDS:
            continue
        if re.fullmatch(r"\d+", word):
            continue
        cleaned.append(word)
    counts = Counter(cleaned)
    return [word for word, _ in counts.most_common(limit)]


def _chunk_segments(segments: list[dict[str, Any]], count: int = 4) -> list[list[dict[str, Any]]]:
    if not segments:
        return []
    target = max(1, min(count, len(segments)))
    chunks: list[list[dict[str, Any]]] = [[] for _ in range(target)]
    duration = seconds(segments[-1].get("end"), len(segments))
    for segment in segments:
        start = seconds(segment.get("start"))
        index = int(clamp(start / max(duration, 1) * target, 0, target - 1))
        chunks[index].append(segment)
    return [chunk for chunk in chunks if chunk]


def _chunk_text(chunk: list[dict[str, Any]]) -> str:
    return "".join(str(item.get("text", "")).strip() for item in chunk)


def _title_from_text(text: str, fallback: str) -> str:
    sentences = split_sentences(text)
    picked = sentences[0] if sentences else fallback
    picked = re.sub(r"^(大家好|朋友们|姐妹们|今天|然后|其实)[，, ]*", "", picked)
    return compact_text(picked, 18) or fallback


def _chain_from_text(text: str, keywords: list[str]) -> list[str]:
    sentences = split_sentences(text)
    units = [compact_text(sentence, 8) for sentence in sentences[:4] if sentence]
    if len(units) < 3:
        units.extend(keywords[: 3 - len(units)])
    if len(units) < 3:
        units.extend(["提出问题", "拆解原因", "给出方法"][: 3 - len(units)])
    return units[:4]


def build_assets(video_path: str | Path, transcript: dict[str, Any]) -> dict[str, Any]:
    full_text = str(transcript.get("full_text", "")).strip()
    segments = transcript.get("segments", []) or []
    source_name = Path(video_path).stem
    keywords = extract_keywords(full_text, limit=10)
    cover_title = _title_from_text(full_text, source_name)
    highlight = keywords[0] if keywords else cover_title[-4:]
    chunks = _chunk_segments(segments, 4)

    chapters = []
    pip_cards = []
    positions = ["left", "right", "left", "right"]
    for index, chunk in enumerate(chunks):
        text = _chunk_text(chunk)
        start = seconds(chunk[0].get("start"))
        end = seconds(chunk[-1].get("end"), start + 5)
        title = _title_from_text(text, f"重点 {index + 1}")
        chain = _chain_from_text(text, keywords)
        chapters.append(
            {
                "start": round(start, 2),
                "duration": round(max(2.5, min(6.0, end - start)), 2),
                "title": title,
            }
        )
        pip_cards.append(
            {
                "start": round(max(0.0, start + 0.2), 2),
                "duration": round(max(4.0, min(7.0, end - start + 0.8)), 2),
                "position": positions[index % len(positions)],
                "label": f"信息节点 {index + 1:02d}",
                "title": title,
                "chain": chain,
                "note": compact_text(text, 34) or "根据当前口播内容自动提炼",
            }
        )

    if not chapters and full_text:
        chapters.append({"start": 0, "duration": 4, "title": cover_title})
        pip_cards.append(
            {
                "start": 1,
                "duration": 5,
                "position": "left",
                "label": "信息节点 01",
                "title": cover_title,
                "chain": _chain_from_text(full_text, keywords),
                "note": compact_text(full_text, 34),
            }
        )

    publish_title = f"{cover_title}，这条讲清楚了"
    topic = keywords[0] if keywords else cover_title
    hashtags = [f"#{word}" for word in keywords[:5]]
    copy = " ".join(
        [
            compact_text(full_text, 80) if full_text else f"围绕「{cover_title}」整理的一条口播内容。",
            "适合想快速理解流程、判断重点、直接落地的人收藏。",
        ]
    )

    return {
        "source_video": str(video_path),
        "cover": {
            "title": cover_title,
            "highlight": highlight,
            "subtitle": "真实案例拆解",
        },
        "top_title": compact_text(cover_title, 16),
        "chapters": chapters,
        "pip_cards": pip_cards,
        "keyword_tags": keywords[:6],
        "subtitles": [
            {
                "start": round(seconds(item.get("start")), 2),
                "end": round(seconds(item.get("end"), seconds(item.get("start")) + 2), 2),
                "text": compact_text(str(item.get("text", "")), 26),
            }
            for item in segments
            if str(item.get("text", "")).strip()
        ],
        "publish": {
            "title": publish_title,
            "topic": topic,
            "copy": copy,
            "hashtags": hashtags,
        },
    }
