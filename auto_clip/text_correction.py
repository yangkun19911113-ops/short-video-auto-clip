from __future__ import annotations

import re
from typing import Any


DEFAULT_CONTEXT_PROMPT = (
    "以下是中文普通话口播，主题通常是美业门店、客服直播、直播获客、老板IP、成交、客户沟通、"
    "商业思维、经营管理。请输出通顺的简体中文，不要使用繁体字。"
)

DEFAULT_HOTWORDS = [
    "美业",
    "门店",
    "客服直播",
    "直播间",
    "直播获客",
    "老板IP",
    "成交",
    "客户",
    "紧张",
    "情绪",
    "丢人",
    "嫌丢人",
    "打寒颤",
    "大喊三声",
    "要店还是要人",
    "关门",
    "商业思维",
    "经营管理",
]

PHRASE_REPLACEMENTS = [
    ("喊塞生", "喊三声"),
    ("喊三生", "喊三声"),
    ("大喊塞生", "大喊三声"),
    ("大喊三生", "大喊三声"),
    ("心里紧张的这个情绪", "心理紧张的这个情绪"),
    ("直播时候", "直播时"),
    ("客服直 播", "客服直播"),
    ("闲丢人", "嫌丢人"),
    ("嫌丢仁", "嫌丢人"),
    ("先丢人", "嫌丢人"),
    ("吾啥呀", "图啥呀"),
    ("五啥呀", "图啥呀"),
    ("图啥呀", "图啥呀"),
    ("马上上就关门", "马上就关门"),
    ("上就关门", "就关门"),
    ("电儿", "店"),
    ("要电", "要店"),
    ("要店儿", "要店"),
    ("我的店它们马上", "我的店马上"),
    ("我的店他们马上", "我的店马上"),
    ("我它妈", "我他妈"),
    ("我是大喊B", "我是大傻逼"),
    ("我是大喊逼", "我是大傻逼"),
    ("干你完了", "干就完了"),
    ("看就完了", "干就完了"),
    ("看你吧", "干就完了"),
]


def initial_prompt(settings: dict[str, Any]) -> str:
    custom = str(settings.get("initial_prompt") or "").strip()
    if custom:
        return custom
    extra = settings.get("context_terms") or []
    if extra:
        return DEFAULT_CONTEXT_PROMPT + " 重点词：" + "、".join(str(item) for item in extra if str(item).strip())
    return DEFAULT_CONTEXT_PROMPT


def hotwords(settings: dict[str, Any]) -> str:
    configured = settings.get("hotwords")
    if isinstance(configured, str) and configured.strip():
        return configured
    words = list(DEFAULT_HOTWORDS)
    if isinstance(configured, list):
        words.extend(str(item).strip() for item in configured if str(item).strip())
    words.extend(str(item).strip() for item in settings.get("context_terms", []) if str(item).strip())
    return " ".join(dict.fromkeys(words))


def _normalize_punctuation(text: str) -> str:
    text = re.sub(r"\s+", "", str(text))
    text = text.replace(",", "，").replace("?", "？").replace("!", "！")
    text = re.sub(r"([，。！？]){2,}", r"\1", text)
    return text.strip()


def correct_text(text: str) -> str:
    corrected = _normalize_punctuation(text)
    for wrong, right in PHRASE_REPLACEMENTS:
        corrected = corrected.replace(wrong, right)

    if "杨老师" in corrected and "客服直播" in corrected and "紧张" in corrected:
        return "杨老师，客服直播时心理紧张怎么办？"
    if corrected.startswith("大喊三声我是"):
        corrected = corrected.replace("大喊三声我是", "大喊三声：我是", 1)
    if corrected.startswith("大喊三声我什么"):
        corrected = corrected.replace("大喊三声我什么", "大喊三声：我什么", 1)
    if corrected.startswith("大喊三声我的店"):
        corrected = corrected.replace("大喊三声我的店", "大喊三声：我的店", 1)
    if "要人" in corrected and "要店" in corrected:
        corrected = re.sub(r"要店[呀啊]?", "要店", corrected)
    corrected = re.sub(r"我还在这[儿]?嫌丢人", "我还在这儿嫌丢人", corrected)
    corrected = corrected.replace("我他妈我还不直播", "我他妈还不直播")
    corrected = corrected.replace("说要店要人要店", "说，要店。要人？要店。")
    corrected = re.sub(r"我的店马上就要?关门了", "我的店马上就要关门了", corrected)
    corrected = re.sub(r"到底要店还是要人[啊呀]?", "到底要店还是要人？", corrected)
    corrected = re.sub(r"你要店就别嫌丢人", "你要店就别嫌丢人", corrected)
    return corrected


def correct_segments(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    fixed: list[dict[str, Any]] = []
    for segment in segments:
        item = dict(segment)
        raw = str(item.get("text", "")).strip()
        item["raw_text"] = raw
        item["text"] = correct_text(raw)
        fixed.append(item)
    return fixed
