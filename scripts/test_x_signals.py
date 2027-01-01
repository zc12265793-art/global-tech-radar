#!/usr/bin/env python3
"""Unit tests for Muse X KOL signals ingestion, grading, rumor isolation & clustering."""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from radar_cluster import cluster_items
from radar_outputs import write_latest_brief_md, write_latest_json
from radar_x_signals import load_x_kol_signals
from render_site import render_site


def run_tests() -> None:
    now = datetime(2027, 1, 1, 16, 0, 0, tzinfo=timezone.utc)
    recent_iso = (now - timedelta(minutes=25)).isoformat().replace("+00:00", "Z")
    stale_gen = (now - timedelta(hours=7)).isoformat().replace("+00:00", "Z")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        sig_path = tmp_dir / "x_kol_signals.json"
        sample = {
            "schema_version": "1.0",
            "generated_at_utc": recent_iso,
            "source_account": "@yichanwuyuwuqiu",
            "probe_health": {"checked_count": 35, "changed_count": 4, "last_x_fetch_status": "ok"},
            "items": [
                {
                    "tweet_id": "1001",
                    "author_handle": "sama",
                    "source_list": "List 1",
                    "published_at": recent_iso,
                    "url": "https://x.com/sama/status/1001",
                    "title_zh": "OpenAI 宣布 GPT-6.5 新版本全量开放",
                    "summary_zh": "官方确认推理成本下降 40%",
                    "raw_text": "OpenAI launches GPT-6.5 with 40% lower inference cost across API tiers.",
                    "grade": "S",
                    "score": 6,
                    "signals": ["hard_fact", "user_impact"],
                    "resonance_count": 3,
                    "has_primary_link": True,
                },
                {
                    "tweet_id": "1002",
                    "author_handle": "insider_ai",
                    "source_list": "List 3",
                    "published_at": recent_iso,
                    "url": "https://x.com/insider_ai/status/1002",
                    "title_zh": "传闻某大厂下周调整 API 定价（待核实）",
                    "summary_zh": "仅单源匿名爆料",
                    "raw_text": "Unconfirmed rumor about API pricing shift.",
                    "grade": "unverified_rumor",
                    "score": 1,
                    "signals": ["unverified_rumor"],
                    "resonance_count": 1,
                    "has_primary_link": False,
                },
                {
                    "tweet_id": "1003",
                    "author_handle": "spammer",
                    "source_list": "List 3",
                    "published_at": recent_iso,
                    "url": "https://x.com/spammer/status/1003",
                    "title_zh": "Big week ahead! Congrats!",
                    "summary_zh": "空话水帖",
                    "raw_text": "Big week ahead!",
                    "grade": "D",
                    "score": 0,
                    "signals": [],
                    "resonance_count": 1,
                    "has_primary_link": False,
                },
                {
                    "tweet_id": "1004",
                    "author_handle": "crypto_bot",
                    "source_list": "List 4",
                    "published_at": recent_iso,
                    "url": "https://x.com/crypto_bot/status/1004",
                    "title_zh": "新币空投 pump.fun 翻倍机会",
                    "summary_zh": "币圈引流",
                    "raw_text": "pump.fun memecoin",
                    "grade": "A",
                    "score": 4,
                    "signals": ["hard_fact"],
                    "resonance_count": 1,
                    "has_primary_link": True,
                },
            ],
        }
        sig_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")

        verified, rumors, meta, health = load_x_kol_signals(
            now_utc=now, max_age_hours=72, signals_file=sig_path
        )
        assert len(verified) == 1, f"expected 1 verified item, got {len(verified)}"
        assert verified[0]["x_grade"] == "S"
        assert verified[0]["x_score"] == 6
        assert len(rumors) == 1, f"expected 1 isolated rumor, got {len(rumors)}"
        assert rumors[0]["x_grade"] == "unverified_rumor"
        assert meta["is_stale"] is False
        assert meta["status"] == "ok"
        assert health["items_kept"] == 1

        # Cross-source clustering preserves x_resonance_seed
        clustered, stats = cluster_items(verified, window_hours=48)
        assert len(clustered) == 1
        assert clustered[0]["report_count"] == 3
        assert stats["multi_source_events"] == 1

        # End-to-end site rendering & brief generation with x_kol + rumors
        payload = {
            "meta": {
                "tier": "tier1",
                "generated_at_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "generated_at_cst": "2027-01-02 00:00:00",
                "config_file": "feeds_tier1_core_30min.json",
                "max_age_hours": 72,
                "sources_total": 1,
                "sources_ok": 1,
                "sources_error": 0,
                "health_rate_pct": 100.0,
                "total_items_72h": len(clustered),
                "total_items_24h": len(clustered),
                "elapsed_sec": 0.1,
                "clustering": stats,
                "excerpts": {"attempted": 0, "enriched": 0, "elapsed_sec": 0.0},
                "topics": {},
                "categories": {"x_kol_realtime": 1},
                "x_kol": meta,
            },
            "items": clustered,
            "unverified_x_rumors": rumors,
            "sources_health": [health],
        }
        site_dir = tmp_dir / "site"
        site_dir.mkdir()
        write_latest_json(site_dir, payload)
        brief_path = write_latest_brief_md(site_dir, payload)
        html_path = render_site(site_dir)
        brief_txt = brief_path.read_text(encoding="utf-8")
        html_txt = html_path.read_text(encoding="utf-8")
        assert "X 核心博主通道 (@yichanwuyuwuqiu)" in brief_txt
        assert "X核心博主雷达" in html_txt
        assert "待核实 X 传闻隔离区" in html_txt

        # Stale (>6h) test
        sample["generated_at_utc"] = stale_gen
        sig_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
        _, _, stale_meta, stale_health = load_x_kol_signals(
            now_utc=now, max_age_hours=72, signals_file=sig_path
        )
        assert stale_meta["is_stale"] is True
        assert stale_meta["status"] == "stale"
        assert "stale(" in stale_health["error"]

        # Corrupt JSON resilience test (must never raise)
        sig_path.write_text("{not valid json", encoding="utf-8")
        v_bad, r_bad, m_bad, h_bad = load_x_kol_signals(
            now_utc=now, max_age_hours=72, signals_file=sig_path
        )
        assert v_bad == [] and r_bad == []
        assert m_bad["status"] == "unavailable"
        assert h_bad["status"] == "error"

    print("ALL_X_SIGNALS_TESTS_PASSED")


if __name__ == "__main__":
    run_tests()
