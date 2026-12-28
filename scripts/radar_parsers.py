#!/usr/bin/env python3
"""Multi-format parsers for RSS/Atom/YouTube/GitHub/Reddit/HN/HF/OpenRouter."""

from __future__ import annotations

import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any

from radar_utils import CTRL_RE, clean_text, decode_bytes, http_get, parse_datetime


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _child_text(elem: ET.Element, names: tuple[str, ...]) -> str:
    for child in elem:
        if _local_name(child.tag) in names:
            if child.text and child.text.strip():
                return child.text.strip()
            joined = "".join(child.itertext()).strip()
            if joined:
                return joined
    return ""


def _atom_link(elem: ET.Element) -> str:
    fallback = ""
    for child in elem:
        if _local_name(child.tag) == "link":
            href = (child.attrib.get("href") or child.text or "").strip()
            rel = (child.attrib.get("rel") or "alternate").lower()
            if href and rel == "alternate":
                return href
            if href and not fallback:
                fallback = href
    return fallback


def parse_xml_feed(raw: bytes, fallback_url: str) -> list[dict[str, Any]]:
    """Parse RSS 2.0, Atom, YouTube XML, GitHub Releases Atom, Reddit RSS."""
    text = CTRL_RE.sub("", decode_bytes(raw)).lstrip("\ufeff \t\r\n")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        # Attempt stripping undeclared HTML entities
        safe_text = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", text)
        root = ET.fromstring(safe_text)

    root_name = _local_name(root.tag)
    items: list[dict[str, Any]] = []

    if root_name == "feed":
        # Atom / YouTube / GitHub Releases / Reddit Atom
        for entry in root:
            if _local_name(entry.tag) != "entry":
                continue
            title = clean_text(_child_text(entry, ("title",)), 220)
            link = _atom_link(entry) or fallback_url
            dt = parse_datetime(_child_text(entry, ("published", "updated", "date")))
            summary = clean_text(_child_text(entry, ("summary", "content", "description")), 260)
            if not summary:
                for child in entry:
                    if _local_name(child.tag) == "group":
                        summary = clean_text(_child_text(child, ("description",)), 260)
                        break
            if title and link:
                items.append({"title": title, "url": link, "published_dt": dt, "summary": summary})
        return items

    # RSS 2.0 / RDF
    candidates: list[ET.Element] = []
    for elem in root.iter():
        if _local_name(elem.tag) == "item":
            candidates.append(elem)

    for item in candidates:
        title = clean_text(_child_text(item, ("title",)), 220)
        link = _child_text(item, ("link",)) or _atom_link(item) or _child_text(item, ("guid",))
        dt = parse_datetime(_child_text(item, ("pubdate", "date", "published", "updated")))
        summary = clean_text(_child_text(item, ("description", "summary", "encoded")), 260)
        if title and link and link.startswith(("http://", "https://")):
            items.append({"title": title, "url": link, "published_dt": dt, "summary": summary})
    return items


def parse_hn_firebase(
    url: str, opener: urllib.request.OpenerDirector, timeout: int
) -> list[dict[str, Any]]:
    """Parse Hacker News Firebase top/new/best stories JSON."""
    ids = json.loads(decode_bytes(http_get(url, opener, timeout=timeout)))
    if not isinstance(ids, list):
        return []
    items: list[dict[str, Any]] = []
    for story_id in ids[:18]:
        try:
            item_url = f"https://hacker-news.firebaseio.com/v0/item/{story_id}.json"
            story = json.loads(decode_bytes(http_get(item_url, opener, timeout=min(timeout, 6))))
            if not isinstance(story, dict) or not story.get("title"):
                continue
            link = story.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
            dt = parse_datetime(story.get("time"))
            pts = story.get("score", 0)
            cmts = story.get("descendants", 0)
            items.append(
                {
                    "title": clean_text(story["title"], 220),
                    "url": link,
                    "published_dt": dt,
                    "summary": f"HN {pts} pts / {cmts} comments",
                }
            )
        except Exception:
            continue
    return items


def parse_json_feed(raw: bytes, url: str) -> list[dict[str, Any]]:
    """Parse HuggingFace Daily Papers, OpenRouter Models, or generic JSON Feed."""
    data = json.loads(decode_bytes(raw))
    items: list[dict[str, Any]] = []

    # HuggingFace Daily Papers: list of {paper: {id, title, summary}, publishedAt}
    if "huggingface.co/api/daily_papers" in url and isinstance(data, list):
        for row in data[:40]:
            paper = row.get("paper") if isinstance(row, dict) else None
            if not isinstance(paper, dict):
                continue
            pid = paper.get("id") or ""
            title = clean_text(paper.get("title") or row.get("title"), 220)
            dt = parse_datetime(row.get("publishedAt") or paper.get("publishedAt"))
            summary = clean_text(paper.get("summary") or row.get("summary"), 260)
            if title and pid:
                items.append(
                    {
                        "title": title,
                        "url": f"https://huggingface.co/papers/{pid}",
                        "published_dt": dt,
                        "summary": summary,
                    }
                )
        return items

    # OpenRouter Models API: {"data": [{id, name, created, description}]}
    if "openrouter.ai/api/v1/models" in url and isinstance(data, dict) and isinstance(data.get("data"), list):
        models = sorted(data["data"], key=lambda m: m.get("created") or 0, reverse=True)
        for m in models[:40]:
            mid = m.get("id") or ""
            name = clean_text(m.get("name") or mid, 220)
            dt = parse_datetime(m.get("created"))
            desc = clean_text(m.get("description"), 260)
            if name and mid:
                items.append(
                    {
                        "title": f"[Model] {name}",
                        "url": f"https://openrouter.ai/models/{mid}",
                        "published_dt": dt,
                        "summary": desc,
                    }
                )
        return items

    # HN Algolia API: {"hits": [{title, url, objectID, created_at, points, num_comments}]}
    if "hn.algolia.com/api/v1/search" in url and isinstance(data, dict) and isinstance(data.get("hits"), list):
        for hit in data["hits"][:30]:
            title = clean_text(hit.get("title") or hit.get("story_title"), 220)
            oid = hit.get("objectID") or ""
            link = hit.get("url") or hit.get("story_url") or (f"https://news.ycombinator.com/item?id={oid}" if oid else "")
            dt = parse_datetime(hit.get("created_at") or hit.get("created_at_i"))
            pts = hit.get("points") or 0
            cmts = hit.get("num_comments") or 0
            if title and link:
                items.append({"title": title, "url": link, "published_dt": dt, "summary": f"HN {pts} pts / {cmts} comments"})
        return items

    # Lobsters JSON: list of {title, url, short_id_url, created_at, description}
    if "lobste.rs/" in url and isinstance(data, list):
        for row in data[:35]:
            if not isinstance(row, dict):
                continue
            title = clean_text(row.get("title"), 220)
            link = row.get("url") or row.get("short_id_url") or row.get("comments_url")
            dt = parse_datetime(row.get("created_at"))
            summary = clean_text(row.get("description") or (", ".join(row.get("tags") or [])), 260)
            if title and isinstance(link, str) and link.startswith(("http://", "https://")):
                items.append({"title": title, "url": link, "published_dt": dt, "summary": summary})
        return items

    # Generic JSON Feed / NewsNow / OpenReview / list of objects
    rows = None
    if isinstance(data, dict):
        rows = data.get("items") or data.get("data") or data.get("articles") or data.get("groups")
        fallback_dt = parse_datetime(data.get("updatedTime") or data.get("updated_at"))
    else:
        rows = data
        fallback_dt = None
    if isinstance(rows, list):
        for row in rows[:40]:
            if not isinstance(row, dict):
                continue
            title = clean_text(row.get("title") or row.get("name") or row.get("id"), 220)
            link = row.get("url") or row.get("mobileUrl") or row.get("external_url") or row.get("link") or row.get("html_url")
            dt = parse_datetime(
                row.get("date_published")
                or row.get("pubDate")
                or row.get("published_at")
                or row.get("publishedAt")
                or row.get("created_at")
                or row.get("created")
                or row.get("mdate")
                or row.get("cdate")
                or row.get("time")
            ) or fallback_dt
            summary = clean_text(row.get("summary") or row.get("content_text") or row.get("description"), 260)
            if title and isinstance(link, str) and link.startswith(("http://", "https://")):
                items.append({"title": title, "url": link, "published_dt": dt, "summary": summary})
    return items


def fetch_and_parse_source(
    source: dict[str, Any],
    opener: urllib.request.OpenerDirector,
    timeout: int = 10,
) -> list[dict[str, Any]]:
    """Fetch a single source and route to the appropriate parser."""
    url = (source.get("collect_url") or source.get("url") or "").strip()
    if not url:
        raise ValueError("Missing collect_url/url")
    method = (source.get("collect_method") or "").lower()

    if "hacker-news.firebaseio.com/v0/" in url and url.endswith(".json"):
        return parse_hn_firebase(url, opener, timeout)

    raw = http_get(url, opener, timeout=timeout)
    stripped = raw.lstrip()
    is_json = (
        "json" in method
        or url.endswith(".json")
        or "api/daily_papers" in url
        or "api/v1/models" in url
        or stripped.startswith((b"{", b"["))
    )
    if is_json:
        return parse_json_feed(raw, url)
    return parse_xml_feed(raw, source.get("url") or url)
