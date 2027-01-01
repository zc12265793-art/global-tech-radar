#!/usr/bin/env python3
"""Ingest and validate Muse 20-min X KOL signals snapshot for Global Tech Radar."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request

from radar_filters import should_drop_item
from radar_utils import build_opener, normalize_url

DEFAULT_X_SIGNALS_URL = (
    "https://raw.githubusercontent.com/zc12265793-art/global-tech-radar/"
    "x-signals-data/data/x_kol_signals.json"
)
STALE_THRESHOLD_MINUTES = 360  # 6 hours


def _parse_iso_utc(raw: Any) -> datetime | None:
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def _load_raw_payload(
    signals_file: Path | None,
    signals_url: str | None,
    proxy: str | None,
    timeout: int,
) -> tuple[dict[str, Any] | None, str, str]:
    """Return (payload_dict, source_used, error_msg). Never raises."""
    if signals_file and signals_file.exists():
        try:
            data = json.loads(signals_file.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                return data, f"file:{signals_file.name}", ""
            return None, f"file:{signals_file.name}", "invalid_schema"
        except Exception as exc:
            return None, f"file:{signals_file.name}", f"{type(exc).__name__}: {str(exc)[:120]}"

    if signals_url:
        try:
            opener = build_opener(proxy)
            req = Request(signals_url, headers={"User-Agent": "GlobalTechRadar/1.0"})
            with opener.open(req, timeout=max(4, min(timeout, 12))) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw)
            if isinstance(data, dict) and isinstance(data.get("items"), list):
                return data, "remote:x-signals-data", ""
            return None, "remote:x-signals-data", "invalid_schema"
        except Exception as exc:
            return None, "remote:x-signals-data", f"{type(exc).__name__}: {str(exc)[:120]}"

    return None, "none", "not_configured"


def load_x_kol_signals(
    now_utc: datetime,
    max_age_hours: int = 72,
    signals_file: Path | None = None,
    signals_url: str | None = None,
    proxy: str | None = None,
    timeout: int = 8,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Load, validate, and route X KOL signals.

    Returns:
      (verified_items, isolated_rumors, x_kol_meta, synthetic_health_row)
    """
    payload, origin_used, load_err = _load_raw_payload(signals_file, signals_url, proxy, timeout)

    if payload is None:
        meta = {
            "status": "unavailable" if load_err != "not_configured" else "disabled",
            "origin": origin_used,
            "generated_at_utc": "",
            "age_minutes": None,
            "is_stale": True,
            "stale_threshold_minutes": STALE_THRESHOLD_MINUTES,
            "source_account": "",
            "probe_health": {},
            "items_total": 0,
            "items_kept": 0,
            "rumors_isolated": 0,
            "error": load_err,
        }
        health = {
            "id": "muse_x_kol_realtime",
            "name": "X 核心博主雷达 (Muse)",
            "category": "x_kol_realtime",
            "collect_url": signals_url or (str(signals_file) if signals_file else ""),
            "status": "error" if load_err != "not_configured" else "empty",
            "items_fetched": 0,
            "items_kept": 0,
            "latency_ms": 0,
            "error": load_err,
        }
        return [], [], meta, health

    gen_dt = _parse_iso_utc(payload.get("generated_at_utc"))
    age_min = round(max(0.0, (now_utc - gen_dt).total_seconds() / 60.0), 1) if gen_dt else None
    is_stale = (age_min is None) or (age_min > STALE_THRESHOLD_MINUTES)

    cutoff = now_utc - timedelta(hours=max_age_hours)
    cutoff_24h = now_utc - timedelta(hours=24)
    future_limit = now_utc + timedelta(hours=6)

    verified: list[dict[str, Any]] = []
    rumors: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    raw_items = payload.get("items") or []

    for row in raw_items:
        if not isinstance(row, dict):
            continue
        tweet_id = str(row.get("tweet_id") or "").strip()
        url = str(row.get("url") or "").strip()
        if not url:
            continue
        dedup_key = tweet_id or normalize_url(url)
        if dedup_key in seen_ids:
            continue
        seen_ids.add(dedup_key)

        grade_raw = str(row.get("grade") or "").strip()
        grade_up = grade_raw.upper()
        signals = [str(s).strip() for s in (row.get("signals") or []) if str(s).strip()]

        if grade_up == "D":
            continue

        dt = _parse_iso_utc(row.get("published_at"))
        if dt is None:
            continue
        if dt > future_limit:
            dt = now_utc
        if dt < cutoff:
            continue

        handle = str(row.get("author_handle") or row.get("author") or "").strip().lstrip("@")
        source_name = f"X @{handle}" if handle else "X 核心博主"
        raw_text = str(row.get("raw_text") or "").strip()
        title_zh = str(row.get("title_zh") or row.get("title") or "").strip()
        summary_zh = str(row.get("summary_zh") or row.get("summary") or "").strip()
        title = title_zh or (raw_text[:110] if raw_text else "")
        summary = summary_zh or (raw_text[:260] if raw_text else "")
        if not title:
            continue

        if should_drop_item(title, f"{summary} {raw_text}", url, source_name):
            continue

        score_val = row.get("score")
        try:
            score = int(score_val) if score_val is not None else (4 if grade_up in ("S", "A") else 3)
        except Exception:
            score = 3

        is_rumor = (
            grade_raw.lower() == "unverified_rumor"
            or "unverified_rumor" in {s.lower() for s in signals}
        )

        rec: dict[str, Any] = {
            "title": title,
            "url": url,
            "norm_url": normalize_url(url),
            "published_at": dt.isoformat().replace("+00:00", "Z"),
            "published_ts": int(dt.timestamp()),
            "is_24h": dt >= cutoff_24h,
            "summary": summary,
            "source_id": f"x_kol:{handle.lower() or 'unknown'}",
            "source_name": source_name,
            "category": "x_kol_realtime",
            "sub_category": str(row.get("source_list") or "X KOL"),
            "region_lang": "zh" if title_zh else "en",
            "x_tweet_id": tweet_id,
            "x_author": handle,
            "x_grade": "unverified_rumor" if is_rumor else (grade_up if grade_up in ("S", "A", "B") else "B"),
            "x_score": score,
            "x_signals": signals,
            "x_has_primary_link": bool(row.get("has_primary_link", True)),
            "x_resonance_seed": max(1, int(row.get("resonance_count") or 1)),
        }
        if raw_text and len(raw_text) > len(summary):
            rec["full_excerpt"] = raw_text[:1200]

        if is_rumor:
            rumors.append(rec)
            continue

        # Enforce agreed threshold: >=3 enters pool (4+ S/A, 3 B), <=2 dropped
        if score <= 2 or grade_up not in ("S", "A", "B", ""):
            continue
        verified.append(rec)

    verified.sort(key=lambda x: (-(x.get("x_score") or 0), -(x.get("published_ts") or 0)))
    rumors.sort(key=lambda x: -(x.get("published_ts") or 0))

    probe_health = payload.get("probe_health") if isinstance(payload.get("probe_health"), dict) else {}
    status_str = "stale" if is_stale else ("ok" if verified else "empty")
    meta = {
        "status": status_str,
        "origin": origin_used,
        "generated_at_utc": gen_dt.strftime("%Y-%m-%dT%H:%M:%SZ") if gen_dt else "",
        "age_minutes": age_min,
        "is_stale": is_stale,
        "stale_threshold_minutes": STALE_THRESHOLD_MINUTES,
        "source_account": str(payload.get("source_account") or ""),
        "probe_health": probe_health,
        "items_total": len(raw_items),
        "items_kept": len(verified),
        "rumors_isolated": len(rumors),
        "error": "",
    }
    health = {
        "id": "muse_x_kol_realtime",
        "name": f"X 核心博主雷达 ({meta['source_account'] or 'Muse'})",
        "category": "x_kol_realtime",
        "collect_url": signals_url or (str(signals_file) if signals_file else ""),
        "status": "empty" if not verified else "ok",
        "items_fetched": len(raw_items),
        "items_kept": len(verified),
        "latency_ms": 0,
        "error": f"stale({age_min}m>{STALE_THRESHOLD_MINUTES}m)" if is_stale and age_min is not None else "",
    }
    return verified, rumors, meta, health
