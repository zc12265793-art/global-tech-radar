#!/usr/bin/env python3
"""0-Token concurrent full-text article excerpt extractor (pure Python stdlib)."""

from __future__ import annotations

import html
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from radar_utils import build_opener, decode_bytes, http_get

SKIP_URL_PATTERNS = (
    ".pdf", ".zip", ".tar.gz", ".mp4", ".mp3", ".png", ".jpg", ".jpeg",
    "youtube.com/watch", "youtu.be/", "news.ycombinator.com/item",
    "arxiv.org/pdf/", "x.com/", "twitter.com/",
)
SHORT_SUMMARY_HINTS = ("点击查看原文", "read more", "continue reading", "view full", "comments")

DROP_BLOCK_RE = re.compile(
    r"<(script|style|noscript|svg|nav|header|footer|aside|form|iframe|button)[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
ARTICLE_RE = re.compile(r"<(?:article|main)\b[^>]*>(.*?)</(?:article|main)>", re.IGNORECASE | re.DOTALL)
P_TAG_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.IGNORECASE | re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def _clean_html_fragment(fragment: str) -> str:
    text = TAG_RE.sub(" ", fragment)
    text = html.unescape(text)
    return WS_RE.sub(" ", text).strip()


def extract_article_text(raw_html: str, max_chars: int = 1150) -> str:
    """Strip boilerplate HTML and extract the leading 1,000-1,200 chars of body text."""
    cleaned = COMMENT_RE.sub(" ", raw_html)
    cleaned = DROP_BLOCK_RE.sub(" ", cleaned)

    # Prefer <article> or <main> container if present and rich enough
    container = cleaned
    m = ARTICLE_RE.search(cleaned)
    if m and len(m.group(1)) >= 200:
        container = m.group(1)

    # Extract meaningful <p> paragraphs first
    paragraphs: list[str] = []
    for pm in P_TAG_RE.finditer(container):
        ptxt = _clean_html_fragment(pm.group(1))
        if len(ptxt) >= 28:
            paragraphs.append(ptxt)
            if sum(len(p) for p in paragraphs) >= max_chars + 200:
                break

    if paragraphs:
        body = "\n\n".join(paragraphs)
    else:
        body = _clean_html_fragment(container)

    if len(body) < 80:
        return ""
    if len(body) > max_chars:
        body = body[: max_chars - 1].rstrip() + "…"
    return body


def _should_skip_url(url: str) -> bool:
    lu = (url or "").lower()
    if not lu.startswith(("http://", "https://")):
        return True
    return any(p in lu for p in SKIP_URL_PATTERNS)


def _select_targets(items: list[dict[str, Any]], max_items: int) -> list[dict[str, Any]]:
    """Prioritize resonant events, big_tech/hard_tech top 50, and short-summary items."""
    selected: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    def add_item(it: dict[str, Any]) -> None:
        oid = id(it)
        if oid in seen_ids or len(selected) >= max_items:
            return
        if _should_skip_url(it.get("url", "")):
            return
        seen_ids.add(oid)
        selected.append(it)

    # 1. All cross-source resonant events (highest report_count first)
    resonant = sorted(
        [x for x in items if (x.get("report_count") or 1) >= 2],
        key=lambda x: (-(x.get("report_count") or 1), -(x.get("published_ts") or 0)),
    )
    for it in resonant:
        add_item(it)

    # 2. Top 50 from big_tech_labs & hard_tech_frontier
    top_core = [x for x in items if x.get("category") in ("big_tech_labs", "hard_tech_frontier")][:50]
    for it in top_core:
        add_item(it)

    # 3. Items with very short summary or placeholder hints
    for it in items:
        if len(selected) >= max_items:
            break
        s = (it.get("summary") or "").strip()
        sl = s.lower()
        if len(s) < 40 or any(h in sl for h in SHORT_SUMMARY_HINTS):
            add_item(it)

    return selected


def _fetch_excerpt(url: str, proxy: str | None, timeout: int) -> str:
    try:
        opener = build_opener(proxy)
        raw = http_get(
            url,
            opener,
            timeout=timeout,
            accept="text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
        )
        # Cap decoding size to 400KB to keep regex fast
        text = decode_bytes(raw[:400_000])
        if "<html" not in text[:2000].lower() and "<p" not in text[:4000].lower():
            return ""
        return extract_article_text(text)
    except Exception:
        return ""


def enrich_excerpts(
    items: list[dict[str, Any]],
    proxy: str | None = None,
    max_items: int = 100,
    workers: int = 16,
    timeout: int = 6,
    budget_sec: float = 22.0,
) -> dict[str, Any]:
    """Concurrently enrich selected Tier 1 items with full_excerpt (strictly silent on failure)."""
    t0 = time.monotonic()
    targets = _select_targets(items, max_items=max_items)
    enriched = 0

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        fut_map = {pool.submit(_fetch_excerpt, it["url"], proxy, timeout): it for it in targets}
        try:
            for fut in as_completed(fut_map, timeout=budget_sec):
                it = fut_map[fut]
                try:
                    excerpt = fut.result(timeout=0.5)
                except Exception:
                    excerpt = ""
                if excerpt:
                    it["full_excerpt"] = excerpt
                    enriched += 1
        except TimeoutError:
            pass

    return {
        "attempted": len(targets),
        "enriched": enriched,
        "elapsed_sec": round(time.monotonic() - t0, 2),
    }
