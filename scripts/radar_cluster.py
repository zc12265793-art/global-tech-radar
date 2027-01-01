#!/usr/bin/env python3
"""0-Token L1 URL dedup + L2 48h cross-source semantic event clustering."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

AUTHORITY_RANK = {
    "big_tech_labs": 0,
    "hard_tech_frontier": 1,
    "x_kol_realtime": 2,
    "research_think_tanks": 3,
    "kol_bloggers_podcasts": 4,
    "intl_tech_media": 5,
    "realtime_boards_aggregators": 6,
    "github_awesome_lists": 7,
    "chinese_global_tech": 8,
}

EN_STOP = {
    "the", "and", "for", "with", "from", "that", "this", "into", "over", "after",
    "about", "will", "have", "has", "are", "was", "were", "new", "how", "why",
    "what", "its", "your", "our", "can", "may", "now", "out", "off", "all",
    "more", "says", "said", "just", "gets", "here", "make", "makes", "using",
    "launch", "launches", "launched", "announces", "announced", "release",
    "releases", "released", "update", "updates", "report", "reports", "news",
    "blog", "post", "video", "podcast", "show", "ask", "tell", "first", "next",
    "than", "then", "when", "where", "who", "you", "they", "their", "been",
}

ZH_FILLER_BI = {"发布", "推出", "宣布", "最新", "官方", "报告", "消息", "今日", "刚刚", "重磅", "来了", "正式"}

EN_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+\-]{1,}")
CJK_SEG_RE = re.compile(r"[\u4e00-\u9fff]{2,}")
DIGIT_RE = re.compile(r"\d")


def _extract_fingerprint(title: str) -> tuple[set[str], set[str]]:
    """Extract (all_tokens, strong_entities) from title without AI tokens."""
    tokens: set[str] = set()
    entities: set[str] = set()
    raw_words = EN_TOKEN_RE.findall(title)
    for idx, w in enumerate(raw_words):
        lw = w.lower().strip(".-+")
        if len(lw) < 2 or lw in EN_STOP:
            continue
        tokens.add(lw)
        # Proper noun (capitalized mid-sentence, ALLCAPS acronym, CamelCase, or version/number)
        if DIGIT_RE.search(lw) or w.isupper() or (idx > 0 and w[0].isupper()) or any(c.isupper() for c in w[1:]):
            entities.add(lw)

    for seg in CJK_SEG_RE.findall(title):
        for i in range(len(seg) - 1):
            bi = seg[i : i + 2]
            if bi not in ZH_FILLER_BI:
                tokens.add(bi)
                if len(seg) <= 4:
                    entities.add(bi)
    return tokens, entities


def _auth_key(item: dict[str, Any]) -> tuple[int, int]:
    """Lower rank is more authoritative; tie-break by newest timestamp."""
    rank = AUTHORITY_RANK.get(item.get("category", ""), 99)
    return (rank, -(item.get("published_ts") or 0))


def _also_entry(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_name": item.get("source_name", ""),
        "category": item.get("category", ""),
        "url": item.get("url", ""),
        "title": item.get("title", ""),
        "published_at": item.get("published_at", ""),
    }


def cluster_items(items: list[dict[str, Any]], window_hours: int = 48) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Run L1 normalized-URL dedup + L2 48h cross-source event clustering."""
    raw_count = len(items)
    sorted_items = sorted(items, key=lambda x: x.get("published_ts") or 0, reverse=True)

    # L1: Exact normalized URL dedup (keep highest-authority source, attach others)
    l1_map: dict[str, list[dict[str, Any]]] = {}
    l1_order: list[str] = []
    for it in sorted_items:
        key = it.get("norm_url") or it.get("url", "")
        if key not in l1_map:
            l1_map[key] = [it]
            l1_order.append(key)
        else:
            l1_map[key].append(it)

    l1_items: list[dict[str, Any]] = []
    for key in l1_order:
        group = sorted(l1_map[key], key=_auth_key)
        primary = dict(group[0])
        primary.pop("norm_url", None)
        primary["_extras"] = group[1:]
        l1_items.append(primary)

    l1_deduped = raw_count - len(l1_items)

    # L2: 48h cross-source semantic clustering via fast inverted index
    window_sec = window_hours * 3600
    clusters: list[dict[str, Any]] = []
    inv_index: dict[str, list[int]] = defaultdict(list)

    for it in l1_items:
        toks, ents = _extract_fingerprint(it.get("title", ""))
        ts = it.get("published_ts") or 0

        cand_hits: dict[int, int] = defaultdict(int)
        for tok in toks:
            postings = inv_index.get(tok)
            if postings and len(postings) <= 30:
                for cid in postings:
                    cand_hits[cid] += 1

        best_cid = -1
        best_score = 0.0
        for cid, shared_cnt in cand_hits.items():
            if shared_cnt < 2:
                continue
            cl = clusters[cid]
            if abs(ts - cl["latest_ts"]) > window_sec:
                continue
            ctoks = cl["tokens"]
            cents = cl["entities"]
            inter = len(toks & ctoks)
            if inter < 2:
                continue
            union = len(toks | ctoks)
            jaccard = inter / union if union else 0.0
            min_len = min(len(toks), len(ctoks))
            overlap = inter / min_len if min_len else 0.0
            ent_shared = len(ents & cents)

            matched = jaccard >= 0.42 or (ent_shared >= 2 and overlap >= 0.55 and inter >= 3)
            if matched and jaccard > best_score:
                best_score = jaccard
                best_cid = cid

        if best_cid >= 0:
            cl = clusters[best_cid]
            cl["members"].append(it)
            cl["members"].extend(it.pop("_extras", []))
            cl["tokens"] |= toks
            cl["entities"] |= ents
            cl["latest_ts"] = max(cl["latest_ts"], ts)
        else:
            cid = len(clusters)
            extras = it.pop("_extras", [])
            clusters.append(
                {
                    "members": [it] + extras,
                    "tokens": set(toks),
                    "entities": set(ents),
                    "latest_ts": ts,
                }
            )
            for tok in toks:
                if len(inv_index[tok]) < 35:
                    inv_index[tok].append(cid)

    # Finalize each cluster: pick most authoritative primary, fold others
    final_items: list[dict[str, Any]] = []
    multi_source_events = 0
    for cl in clusters:
        members = sorted(cl["members"], key=_auth_key)
        primary = dict(members[0])
        primary["is_24h"] = any(m.get("is_24h") for m in members)

        seen_sources = {primary.get("source_name", "")}
        also: list[dict[str, Any]] = []
        for m in members[1:]:
            sname = m.get("source_name", "")
            if sname in seen_sources:
                continue
            seen_sources.add(sname)
            also.append(_also_entry(m))

        seed_rc = max(1, int(primary.get("x_resonance_seed") or 1))
        primary["report_count"] = max(seed_rc, 1 + len(also))
        primary["also_reported_by"] = also
        if primary["report_count"] > 1:
            multi_source_events += 1
        final_items.append(primary)

    final_items.sort(key=lambda x: x.get("published_ts") or 0, reverse=True)
    l2_folded = len(l1_items) - len(final_items)
    stats = {
        "raw_items": raw_count,
        "l1_url_deduped": l1_deduped,
        "l2_cluster_folded": l2_folded,
        "final_events": len(final_items),
        "multi_source_events": multi_source_events,
    }
    return final_items, stats
