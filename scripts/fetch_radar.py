#!/usr/bin/env python3
"""0-Token concurrent global tech radar fetcher (Tier 1 / Tier 2 + L1/L2 clustering)."""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
HUB_DIR = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from radar_cluster import cluster_items
from radar_excerpt import enrich_excerpts
from radar_filters import github_repo_key, should_drop_item
from radar_outputs import (
    CATEGORY_ORDER,
    CST,
    write_feed_xml,
    write_latest_brief_md,
    write_latest_json,
)
from radar_parsers import fetch_and_parse_source
from radar_tags import tag_items
from radar_utils import build_opener, load_feeds, normalize_url, resolve_proxy
from radar_x_signals import DEFAULT_X_SIGNALS_URL, load_x_kol_signals
from render_site import render_site

TIER_DEFAULTS = {
    "tier1": {"config": "config/feeds_tier1_core_30min.json", "workers": 32, "timeout": 10},
    "tier2": {"config": "config/feeds_tier2_broad_6h.json", "workers": 40, "timeout": 8},
}


def _fetch_one(
    source: dict[str, Any],
    proxy: str | None,
    timeout: int,
    now_utc: datetime,
    max_age_hours: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch and filter one source; never raises to main loop."""
    t0 = time.monotonic()
    src_id = str(source.get("id") or source.get("name") or "unknown")
    src_name = str(source.get("name") or src_id)
    src_cat = str(source.get("category") or "未分类")
    src_sub = str(source.get("sub_category") or "")
    src_lang = str(source.get("region_lang") or "")
    collect_url = str(source.get("collect_url") or source.get("url") or "")

    health: dict[str, Any] = {
        "id": src_id, "name": src_name, "category": src_cat,
        "collect_url": collect_url, "status": "ok",
        "items_fetched": 0, "items_kept": 0, "latency_ms": 0, "error": "",
    }
    kept: list[dict[str, Any]] = []
    cutoff = now_utc - timedelta(hours=max_age_hours)
    cutoff_24h = now_utc - timedelta(hours=24)
    future_limit = now_utc + timedelta(hours=6)

    try:
        opener = build_opener(proxy)
        raw_items = fetch_and_parse_source(source, opener, timeout=timeout)
        health["items_fetched"] = len(raw_items)
        for item in raw_items:
            dt = item.get("published_dt")
            if dt is None:
                continue
            if dt > future_limit:
                dt = now_utc
            if dt < cutoff:
                continue
            title = item.get("title", "")
            url = item.get("url", "")
            summary = item.get("summary", "")
            if should_drop_item(title, summary, url, src_name):
                continue
            kept.append(
                {
                    "title": title,
                    "url": url,
                    "norm_url": normalize_url(url),
                    "published_at": dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "published_ts": int(dt.timestamp()),
                    "is_24h": dt >= cutoff_24h,
                    "summary": summary,
                    "source_id": src_id,
                    "source_name": src_name,
                    "category": src_cat,
                    "sub_category": src_sub,
                    "region_lang": src_lang,
                }
            )
        health["items_kept"] = len(kept)
        if not raw_items:
            health["status"] = "empty"
    except Exception as exc:
        health["status"] = "error"
        health["error"] = f"{type(exc).__name__}: {str(exc)[:140]}"
    finally:
        health["latency_ms"] = int((time.monotonic() - t0) * 1000)
    return kept, health


def _limit_github_releases_24h(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep at most 1 latest release per GitHub repo within 24h."""
    items.sort(key=lambda x: x["published_ts"], reverse=True)
    seen_gh_24h: set[str] = set()
    filtered: list[dict[str, Any]] = []
    for it in items:
        repo = github_repo_key(it.get("url", ""))
        if repo and it.get("is_24h"):
            if repo in seen_gh_24h:
                continue
            seen_gh_24h.add(repo)
        filtered.append(it)
    return filtered


def run_radar(
    tier: str,
    config_path: Path,
    output_dir: Path,
    proxy: str | None,
    workers: int,
    timeout: int,
    max_age_hours: int,
    limit_feeds: int,
    do_render: bool,
    x_signals_file: Path | None = None,
    x_signals_url: str | None = None,
) -> dict[str, Any]:
    """Execute concurrent radar fetch, L1+L2 clustering, and write outputs."""
    t_start = time.monotonic()
    feeds = load_feeds(config_path)
    if limit_feeds > 0:
        feeds = feeds[:limit_feeds]

    now_utc = datetime.now(timezone.utc)
    all_items: list[dict[str, Any]] = []
    sources_health: list[dict[str, Any]] = []

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [pool.submit(_fetch_one, src, proxy, timeout, now_utc, max_age_hours) for src in feeds]
        for fut in as_completed(futures):
            items, health = fut.result()
            all_items.extend(items)
            sources_health.append(health)

    x_kol_meta: dict[str, Any] = {"status": "disabled", "items_kept": 0, "rumors_isolated": 0, "is_stale": False}
    unverified_x_rumors: list[dict[str, Any]] = []
    if tier == "tier1":
        x_items, unverified_x_rumors, x_kol_meta, x_health = load_x_kol_signals(
            now_utc=now_utc,
            max_age_hours=max_age_hours,
            signals_file=x_signals_file,
            signals_url=x_signals_url,
            proxy=proxy,
            timeout=timeout,
        )
        if x_items:
            all_items.extend(x_items)
        if x_kol_meta.get("status") != "disabled":
            sources_health.append(x_health)

    all_items = _limit_github_releases_24h(all_items)
    clustered, cluster_stats = cluster_items(all_items, window_hours=48)
    topic_counts = tag_items(clustered)
    excerpt_stats = (
        enrich_excerpts(clustered, proxy=proxy, max_items=100, workers=16, timeout=6)
        if tier == "tier1"
        else {"attempted": 0, "enriched": 0, "elapsed_sec": 0.0}
    )

    sources_health.sort(key=lambda h: (h["status"] != "ok", h["category"], h["name"]))
    ok_count = sum(1 for h in sources_health if h["status"] in ("ok", "empty"))
    total_src = len(sources_health)
    health_pct = round((ok_count / total_src * 100.0), 1) if total_src else 0.0
    items_24h = sum(1 for x in clustered if x["is_24h"])

    rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    cat_counts: dict[str, int] = {}
    for it in clustered:
        cat = it["category"]
        cat_counts[cat] = cat_counts.get(cat, 0) + 1
    ordered_cats = dict(sorted(cat_counts.items(), key=lambda kv: (rank.get(kv[0], 999), kv[0])))

    payload: dict[str, Any] = {
        "meta": {
            "tier": tier,
            "generated_at_utc": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "generated_at_cst": now_utc.astimezone(CST).strftime("%Y-%m-%d %H:%M:%S"),
            "config_file": config_path.name,
            "max_age_hours": max_age_hours,
            "sources_total": total_src,
            "sources_ok": ok_count,
            "sources_error": total_src - ok_count,
            "health_rate_pct": health_pct,
            "total_items_72h": len(clustered),
            "total_items_24h": items_24h,
            "elapsed_sec": round(time.monotonic() - t_start, 2),
            "clustering": cluster_stats,
            "excerpts": excerpt_stats,
            "topics": topic_counts,
            "categories": ordered_cats,
            "x_kol": x_kol_meta,
        },
        "items": clustered,
        "unverified_x_rumors": unverified_x_rumors,
        "sources_health": sources_health if tier == "tier1" else sorted(sources_health, key=lambda h: (-h["items_kept"], h["status"] != "error"))[:400],
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    if tier == "tier2":
        write_latest_json(output_dir, payload, filename="tier2_latest.json")
        write_latest_brief_md(output_dir, payload, filename="tier2_brief.md", title_suffix=" [Tier 2 广谱]")
    else:
        write_latest_json(output_dir, payload, filename="latest.json")
        write_latest_brief_md(output_dir, payload, filename="latest_brief.md", title_suffix=" [Tier 1 核心]")
        write_feed_xml(output_dir, payload)
        if do_render:
            render_site(output_dir)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="0-Token Global Tech Radar Fetcher")
    parser.add_argument("--tier", choices=("tier1", "tier2"), default="tier1", help="Target tier (tier1 or tier2)")
    parser.add_argument("--config", default=None, help="Override path to feeds JSON config")
    parser.add_argument("--output-dir", default=str(HUB_DIR / "site"), help="Output site directory")
    parser.add_argument("--proxy", default=None, help="HTTP/HTTPS proxy URL (e.g. http://127.0.0.1:7890)")
    parser.add_argument("--workers", type=int, default=None, help="Concurrent worker threads")
    parser.add_argument("--timeout", type=int, default=None, help="Per-source HTTP timeout in seconds")
    parser.add_argument("--max-age-hours", type=int, default=72, help="Retain items published within N hours")
    parser.add_argument("--limit-feeds", type=int, default=0, help="Limit number of feeds for quick tests")
    parser.add_argument("--no-render", action="store_true", help="Skip HTML index generation")
    parser.add_argument("--x-signals-file", default=None, help="Local path to Muse x_kol_signals.json")
    parser.add_argument("--x-signals-url", default=DEFAULT_X_SIGNALS_URL, help="Remote URL to Muse x_kol_signals.json (pass empty string to disable)")
    args = parser.parse_args()

    defaults = TIER_DEFAULTS[args.tier]
    cfg = Path(args.config) if args.config else (HUB_DIR / defaults["config"])
    if not cfg.is_absolute():
        cfg = (Path.cwd() / cfg).resolve()
        if not cfg.exists():
            cfg = (HUB_DIR / args.config).resolve()
    if not cfg.exists():
        print(f"[ERROR] Config file not found: {cfg}", file=sys.stderr)
        return 1

    workers = args.workers or defaults["workers"]
    timeout = args.timeout or defaults["timeout"]
    proxy = resolve_proxy(args.proxy)
    print(f"[Radar:{args.tier}] Config={cfg.name} | Proxy={proxy or 'DIRECT'} | Workers={workers} | Timeout={timeout}s")
    payload = run_radar(
        tier=args.tier, config_path=cfg, output_dir=Path(args.output_dir),
        proxy=proxy, workers=workers, timeout=timeout,
        max_age_hours=args.max_age_hours, limit_feeds=args.limit_feeds,
        do_render=not args.no_render,
        x_signals_file=Path(args.x_signals_file) if args.x_signals_file else None,
        x_signals_url=(args.x_signals_url or None),
    )
    m = payload["meta"]
    cl = m["clustering"]
    ex = m["excerpts"]
    print(
        f"[Radar:{args.tier}] Done in {m['elapsed_sec']}s | Sources OK: {m['sources_ok']}/{m['sources_total']} "
        f"({m['health_rate_pct']}%) | Events: {m['total_items_72h']} (24h: {m['total_items_24h']}) | "
        f"Clustered: raw={cl['raw_items']} -> L1(-{cl['l1_url_deduped']}) -> L2(-{cl['l2_cluster_folded']}) | "
        f"Multi-source: {cl['multi_source_events']} | Excerpts: {ex['enriched']}/{ex['attempted']} ({ex['elapsed_sec']}s)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
