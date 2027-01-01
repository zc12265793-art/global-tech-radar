#!/usr/bin/env python3
"""Output writers for latest.json, latest_brief.md (with cross-source resonance), and feed.xml."""

from __future__ import annotations

import email.utils
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

CST = timezone(timedelta(hours=8))

CATEGORY_ORDER = (
    "big_tech_labs",
    "x_kol_realtime",
    "hard_tech_frontier",
    "intl_tech_media",
    "kol_bloggers_podcasts",
    "research_think_tanks",
    "realtime_boards_aggregators",
    "github_awesome_lists",
    "chinese_global_tech",
)

CATEGORY_BRIEF_QUOTA = {
    "big_tech_labs": 24,
    "x_kol_realtime": 24,
    "hard_tech_frontier": 20,
    "intl_tech_media": 20,
    "kol_bloggers_podcasts": 20,
    "research_think_tanks": 14,
    "realtime_boards_aggregators": 18,
    "github_awesome_lists": 10,
    "chinese_global_tech": 10,
}

CATEGORY_LABELS = {
    "big_tech_labs": "大厂与 AI 实验室",
    "x_kol_realtime": "X 核心博主雷达",
    "hard_tech_frontier": "前沿硬科技",
    "intl_tech_media": "国际主流科技媒体",
    "kol_bloggers_podcasts": "顶级博主与播客",
    "research_think_tanks": "论文与智库",
    "realtime_boards_aggregators": "实时榜单与社区",
    "github_awesome_lists": "GitHub 开源精选",
    "chinese_global_tech": "中文国际硬核（对照）",
}


def _fmt_cst(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.astimezone(CST).strftime("%m-%d %H:%M")
    except Exception:
        return iso_str[:16]


def _fmt_rfc2822(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return email.utils.format_datetime(dt.astimezone(timezone.utc))
    except Exception:
        return email.utils.format_datetime(datetime.now(timezone.utc))


def _ordered_categories(cats: list[str]) -> list[str]:
    rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    return sorted(cats, key=lambda c: (rank.get(c, 999), c))


def write_latest_json(site_dir: Path, payload: dict[str, Any], filename: str = "latest.json") -> Path:
    """Write structured JSON for machines and frontend."""
    out = site_dir / filename
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def write_latest_brief_md(
    site_dir: Path,
    payload: dict[str, Any],
    limit: int = 120,
    max_per_source: int = 5,
    filename: str = "latest_brief.md",
    title_suffix: str = "",
) -> Path:
    """Write ultra-lightweight Markdown brief with Cross-Source Resonance Top 20 + 8 categories."""
    meta = payload["meta"]
    items = payload["items"]
    cl = meta.get("clustering") or {}

    # 1) Cross-source resonance Top 20 (multi-source events sorted by report_count desc, then recency)
    resonant = sorted(
        [x for x in items if (x.get("report_count") or 1) >= 2],
        key=lambda x: (-(x.get("report_count") or 1), -(x.get("published_ts") or 0)),
    )[:20]
    resonant_urls = {x["url"] for x in resonant}

    # 2) Overseas-first per-category quota selection (excluding already-listed resonant events)
    by_cat: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        if it["url"] in resonant_urls:
            continue
        by_cat[it.get("category") or "未分类"].append(it)

    grouped: dict[str, list[dict[str, Any]]] = {}
    remaining_budget = max(20, limit - len(resonant))
    total_cat_selected = 0

    for cat in _ordered_categories(list(by_cat.keys())):
        if total_cat_selected >= remaining_budget:
            break
        cat_quota = min(CATEGORY_BRIEF_QUOTA.get(cat, 12), remaining_budget - total_cat_selected)
        src_counts: dict[str, int] = defaultdict(int)
        picked: list[dict[str, Any]] = []
        pool = [x for x in by_cat[cat] if x.get("is_24h")] + [x for x in by_cat[cat] if not x.get("is_24h")]
        for it in pool:
            src_key = it.get("source_id") or it.get("source_name") or ""
            if src_counts[src_key] >= max_per_source:
                continue
            picked.append(it)
            src_counts[src_key] += 1
            if len(picked) >= cat_quota:
                break
        if picked:
            grouped[cat] = picked
            total_cat_selected += len(picked)

    lines = [
        f"# Global Tech Radar Brief{title_suffix} (0-Token Auto Feed)",
        "",
        f"- 更新时间 (UTC+8): {meta['generated_at_cst']} | (UTC): {meta['generated_at_utc']}",
        f"- 事件统计: 72h 独立事件 {meta['total_items_72h']} 条（24h: {meta['total_items_24h']} 条）"
        f" | 跨源共振: {cl.get('multi_source_events', len(resonant))} 起 | 折叠重复: {cl.get('l1_url_deduped', 0) + cl.get('l2_cluster_folded', 0)} 条",
        f"- 源健康度: {meta['sources_ok']}/{meta['sources_total']} ({meta['health_rate_pct']}%)",
    ]
    xk = meta.get("x_kol")
    if isinstance(xk, dict) and xk.get("status") not in (None, "disabled"):
        age_txt = f"{xk['age_minutes']}m前" if xk.get("age_minutes") is not None else "未知时间"
        stale_txt = " [⚠️已陈旧>6h]" if xk.get("is_stale") else ""
        lines.append(
            f"- X 核心博主通道 ({xk.get('source_account') or 'Muse'}): 入榜 {xk.get('items_kept', 0)} 条"
            f" | 隔离传闻 {xk.get('rumors_isolated', 0)} 条 | 快照 {age_txt}{stale_txt}"
        )
    lines.append("")

    if resonant:
        lines.append(f"## 🔥 跨源热点共振 Top {len(resonant)}")
        for it in resonant:
            t_str = _fmt_cst(it["published_at"])
            rc = it.get("report_count", 2)
            others = [a["source_name"] for a in (it.get("also_reported_by") or [])[:3]]
            extra = f" (+{', '.join(others)})" if others else ""
            title = it["title"].replace("[", "(").replace("]", ")")
            lines.append(f"- [🔥{rc}源] [{title}]({it['url']}) | {t_str} | {it['source_name']}{extra}")
        lines.append("")

    for cat in _ordered_categories(list(grouped.keys())):
        cat_items = grouped[cat]
        cat_label = CATEGORY_LABELS.get(cat, cat)
        lines.append(f"## {cat_label} [{cat}] ({len(cat_items)})")
        for it in cat_items:
            t_str = _fmt_cst(it["published_at"])
            tag = "" if it.get("is_24h") else " [72h]"
            title = it["title"].replace("[", "(").replace("]", ")")
            lines.append(f"- [{title}]({it['url']}) | {t_str}{tag} | {it['source_name']}")
        lines.append("")

    out = site_dir / filename
    out.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return out


def write_feed_xml(site_dir: Path, payload: dict[str, Any], limit: int = 100) -> Path:
    """Write merged RSS 2.0 XML feed of the latest Top 100 deduplicated events."""
    meta = payload["meta"]
    items = payload["items"][:limit]
    build_date = _fmt_rfc2822(meta["generated_at_utc"])

    xml_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0">',
        "  <channel>",
        "    <title>Global Tech Radar Hub</title>",
        "    <link>./</link>",
        "    <description>0-Token automated global tech &amp; AI radar feed (deduplicated top 100 events).</description>",
        "    <language>zh-cn</language>",
        f"    <lastBuildDate>{escape(build_date)}</lastBuildDate>",
    ]

    for it in items:
        rc = it.get("report_count") or 1
        prefix = f"[🔥{rc}源] " if rc >= 2 else ""
        title = escape(prefix + it["title"])
        link = escape(it["url"])
        cat = escape(it.get("category") or "Tech")
        src = escape(it.get("source_name") or "")
        desc = escape(f"[{src}] {it.get('summary') or it['title']}")
        pub = escape(_fmt_rfc2822(it["published_at"]))
        xml_lines.extend(
            [
                "    <item>",
                f"      <title>{title}</title>",
                f"      <link>{link}</link>",
                f'      <guid isPermaLink="true">{link}</guid>',
                f"      <category>{cat}</category>",
                f"      <pubDate>{pub}</pubDate>",
                f"      <description>{desc}</description>",
                "    </item>",
            ]
        )

    xml_lines.extend(["  </channel>", "</rss>"])
    out = site_dir / "feed.xml"
    out.write_text("\n".join(xml_lines) + "\n", encoding="utf-8")
    return out
