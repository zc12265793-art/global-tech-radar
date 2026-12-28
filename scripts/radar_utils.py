#!/usr/bin/env python3
"""Utility functions for tech_radar_hub: HTTP, time parsing, URL norm, config loader."""

from __future__ import annotations

import email.utils
import gzip
import html
import json
import os
import re
import ssl
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from radar_filters import is_redline, should_drop_item

USER_AGENT = "GlobalTechRadar/1.0 (+https://github.com/)"

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "ref", "ref_src", "fbclid", "gclid", "mc_cid", "mc_eid",
    "spm", "from", "source",
}

TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def resolve_proxy(cli_proxy: str | None) -> str | None:
    """Prefer explicit CLI proxy, then env vars, else direct connection."""
    if cli_proxy is not None:
        val = cli_proxy.strip()
        return val if val else None
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        val = os.environ.get(key, "").strip()
        if val:
            return val
    return None


def build_opener(proxy: str | None) -> urllib.request.OpenerDirector:
    """Create urllib opener with optional proxy and TLS context."""
    handlers: list[Any] = []
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    else:
        handlers.append(urllib.request.ProxyHandler({}))
    ctx = ssl.create_default_context()
    handlers.append(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener(*handlers)


def http_get(
    url: str,
    opener: urllib.request.OpenerDirector,
    timeout: int = 10,
    accept: str = "application/rss+xml, application/atom+xml, application/xml, application/json, text/xml, */*;q=0.8",
) -> bytes:
    """Fetch raw bytes from URL with decompression and clean headers."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": accept,
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        },
    )
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read()
        encoding = (resp.headers.get("Content-Encoding") or "").lower()
        if "gzip" in encoding:
            raw = gzip.decompress(raw)
        elif "deflate" in encoding:
            try:
                raw = zlib.decompress(raw)
            except zlib.error:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        return raw


def decode_bytes(raw: bytes) -> str:
    """Decode HTTP response bytes safely."""
    for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def clean_text(text: str | None, max_len: int = 320) -> str:
    """Strip HTML tags, unescape entities, collapse whitespace."""
    if not text:
        return ""
    cleaned = TAG_RE.sub(" ", str(text))
    cleaned = html.unescape(cleaned)
    cleaned = CTRL_RE.sub("", cleaned)
    cleaned = WS_RE.sub(" ", cleaned).strip()
    if max_len and len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def normalize_url(url: str) -> str:
    """Normalize URL for stable L1 deduplication (strip www./m./tracking/slash)."""
    if not url:
        return ""
    try:
        parsed = urllib.parse.urlsplit(url.strip())
        scheme = (parsed.scheme or "https").lower()
        netloc = parsed.netloc.lower()
        for prefix in ("www.", "m.", "mobile."):
            if netloc.startswith(prefix):
                netloc = netloc[len(prefix) :]
                break
        path = parsed.path.rstrip("/") or "/"
        qs = [
            (k, v)
            for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
            if k.lower() not in TRACKING_PARAMS
        ]
        query = urllib.parse.urlencode(sorted(qs))
        return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))
    except Exception:
        return url.strip()


def parse_datetime(value: Any) -> datetime | None:
    """Parse RFC2822, ISO8601, or Unix timestamp into UTC datetime."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        return parse_datetime(int(text))
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(text)
        if dt is not None:
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:19], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def load_feeds(config_path: Path) -> list[dict[str, Any]]:
    """Load feed list from JSON (supports top-level list or dict wrapper)."""
    data = json.loads(config_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("sources", "feeds", "items", "data"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError(f"Unsupported feeds JSON structure in {config_path}")


__all__ = [
    "CTRL_RE",
    "USER_AGENT",
    "build_opener",
    "clean_text",
    "decode_bytes",
    "http_get",
    "is_redline",
    "load_feeds",
    "normalize_url",
    "parse_datetime",
    "resolve_proxy",
    "should_drop_item",
]
