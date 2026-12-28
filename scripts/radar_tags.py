#!/usr/bin/env python3
"""0-Token 12-track frontier tech topic tagger & language detector."""

from __future__ import annotations

import re
from typing import Any

TRACK_ORDER = (
    "大模型/LLM",
    "Agent/编程",
    "芯片/算力",
    "具身/机器人",
    "航天/太空",
    "能源/核聚变",
    "量子计算",
    "AI生物",
    "自动驾驶/XR",
    "开源发布",
    "商业/融资",
    "政策/安全",
)

TRACK_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("大模型/LLM", (
        "llm", "gpt-", "gpt4", "gpt5", "claude", "gemini", "llama", "deepseek",
        "qwen", "mistral", "grok", "o1", "o3", "o4", "reasoning model", "multimodal",
        "transformer", "fine-tun", "pretrain", "diffusion", "sora", "veo", "whisper",
        "大模型", "语言模型", "多模态", "推理模型", "上下文窗口", "基准测试", "benchmark",
    )),
    ("Agent/编程", (
        "agent", "agentic", "mcp", "cursor", "copilot", "claude code", "codex",
        "devin", "windsurf", "ide", "compiler", "rust", "python", "typescript",
        "sdk", "cli", "workflow", "tool use", "coding", "code generation", "vibe coding",
        "智能体", "编程", "代码生成", "开发工具",
    )),
    ("芯片/算力", (
        "gpu", "nvidia", "blackwell", "h100", "h200", "b200", "b300", "amd", "tsmc",
        "asml", "euv", "lithography", "semiconductor", "chip", "wafer", "hbm", "tpu",
        "npu", "asic", "risc-v", "arm", "intel", "cuda", "inference", "data center",
        "芯片", "算力", "半导体", "光刻机", "显存", "数据中心", "晶圆",
    )),
    ("具身/机器人", (
        "robot", "robotics", "humanoid", "embodied", "optimus", "figure ", "boston dynamics",
        "unitree", "dexterous", "actuator", "teleoperation", "manipulation", "drone",
        "机器人", "具身智能", "人形机器人", "灵巧手", "无人机",
    )),
    ("航天/太空", (
        "spacex", "starship", "falcon", "nasa", "esa", "rocket", "orbital", "satellite",
        "starlink", "lunar", "mars", "spaceflight", "launch vehicle", "blue origin",
        "telescope", "exoplanet", "aerospace", "航天", "火箭", "卫星", "太空", "星舰",
    )),
    ("能源/核聚变", (
        "fusion", "nuclear", "smr", "tokamak", "iter", "solar", "battery", "solid-state",
        "grid", "energy storage", "geothermal", "megawatt", "gigawatt", "power plant",
        "核聚变", "核能", "固态电池", "储能", "新能源", "电网",
    )),
    ("量子计算", (
        "quantum", "qubit", "qec", "error correction", "superconducting", "trapped-ion",
        "photonic quantum", "quantum supremacy", "量子计算", "量子比特", "量子芯片",
    )),
    ("AI生物", (
        "alphafold", "protein", "crispr", "gene edit", "biotech", "genomics", "drug discovery",
        "clinical trial", "mrna", "cell therapy", "bci", "neuralink", "brain-computer",
        "生物医药", "蛋白质", "基因编辑", "脑机接口", "制药",
    )),
    ("自动驾驶/XR", (
        "waymo", "fsd", "autonomous", "self-driving", "robotaxi", "lidar", "ev ",
        "vision pro", "spatial computing", "smart glasses", "ar glasses", "vr headset",
        "xr", "自动驾驶", "无人驾驶", "智能座舱", "头显", "智能眼镜",
    )),
    ("开源发布", (
        "open source", "open-source", "open weights", "apache 2.0", "mit license",
        "github.com/", "release v", "released v", "huggingface", "hugging face",
        "weights released", "开源", "权重开源", "版本发布",
    )),
    ("商业/融资", (
        "funding", "raises $", "raised $", "series a", "series b", "series c", "valuation",
        "acquisition", "acquires", "acquired", "ipo", "revenue", "billion", "vc",
        "startup", "融资", "估值", "收购", "并购", "营收", "独角兽",
    )),
    ("政策/安全", (
        "regulation", "antitrust", "export control", "tariff", "sanction", "copyright",
        "lawsuit", "alignment", "ai safety", "cybersecurity", "vulnerability", "cve-",
        "zero-day", "ransomware", "breach", "policy", "senate", "eu ai act",
        "监管", "法案", "出口管制", "网络安全", "漏洞", "版权", "诉讼", "安全对齐",
    )),
)

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def detect_lang(title: str) -> str:
    """Return 'zh' if title contains >= 2 Chinese characters, else 'en'."""
    return "zh" if len(CJK_RE.findall(title or "")) >= 2 else "en"


def tag_item(item: dict[str, Any], max_topics: int = 3) -> list[str]:
    """Assign up to 3 frontier tech track labels using pure keyword rules."""
    blob = " ".join(
        str(item.get(k) or "")
        for k in ("title", "summary", "sub_category", "source_name", "url")
    ).lower()
    scored: list[tuple[int, int, str]] = []
    for idx, (track, keywords) in enumerate(TRACK_RULES):
        hits = sum(1 for kw in keywords if kw in blob)
        if hits > 0:
            scored.append((-hits, idx, track))
    scored.sort()
    return [t for _, _, t in scored[:max_topics]]


def tag_items(items: list[dict[str, Any]]) -> dict[str, int]:
    """Attach `topics` and `lang` to each item in-place and return track counts."""
    counts: dict[str, int] = {t: 0 for t in TRACK_ORDER}
    for it in items:
        topics = tag_item(it)
        it["topics"] = topics
        it["lang"] = detect_lang(it.get("title", ""))
        for t in topics:
            counts[t] = counts.get(t, 0) + 1
    return {k: v for k, v in counts.items() if v > 0}
