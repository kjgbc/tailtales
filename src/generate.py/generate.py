"""TailTales data pipeline: fetch -> stories -> JSON outputs.

Run from the project root:
    python3 src/generate.py

Outputs:
  data/snapshot-2026-12-07.json   live CoinGecko + GeckoTerminal snapshot
  data/stories-2026-12-07.json    generated stories
  data/memos-2026-12-07.json      unsigned memo templates (one per story)
  docs/data.json                  frontend copy (stories + snapshot meta)

$0 cost, keyless, stdlib only. Rate limit respected by the client
(>= 15 s between calls, exponential backoff on 429).
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.coingecko_client import CoinGeckoClient
from src.solana_memo import build_memo_template, validate_template
from src.stories import LONG_TAIL_MCAP_USD, _num, generate_stories, stories_json

DATE = "2026-12-07"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"[write] {path}")


def _pick_chart_and_detail_ids(snapshot):
    """Top 5 long-tail tokens by 24h gain (+ SOL) for 7d charts,
    and the detail lookups needed for mint addresses."""
    markets = (snapshot.get("markets") or []) + (snapshot.get("markets_page2") or [])
    long_tail = [r for r in markets
                 if (_num(r.get("market_cap")) or 0) < LONG_TAIL_MCAP_USD
                 and _num(r.get("price_change_percentage_24h")) is not None]
    long_tail.sort(key=lambda r: r["price_change_percentage_24h"], reverse=True)
    top5 = [r["id"] for r in long_tail[:5] if r.get("id")]
    # Long-tail volume leader (by vol/mcap) -- gets a chart + detail lookup
    # so the volume-surge story has a chart and a mint attempt.
    lt_vol_sorted = sorted(
        (r for r in long_tail
         if (_num(r.get("market_cap")) or 0) > 0
         and _num(r.get("total_volume")) is not None),
        key=lambda r: r["total_volume"] / r["market_cap"], reverse=True)
    lt_vol_leader = lt_vol_sorted[0]["id"] if lt_vol_sorted else None
    chart_ids = list(dict.fromkeys(top5 + ([lt_vol_leader] if lt_vol_leader else [])
                                   + ["solana"]))
    # detail lookups: biggest mover, volume-surge leader, SOL (for mints)
    detail_ids = list(dict.fromkeys(
        ([top5[0]] if top5 else [])
        + ([lt_vol_leader] if lt_vol_leader else [])
        + ["solana"]))
    return chart_ids, detail_ids


def build_frontend_payload(snapshot, stories):
    """Enriched docs/data.json payload: stories + meta/briefing/archive.

    app.js reads data.meta (snapshot_date/sample/generated_at),
    data.briefing (title/summary/highlights) and data.archive, so all
    three are generated here from the same stories -- a rerun of
    generate.py must never silently drop them.
    """
    pulse = next((s for s in stories if s.get("type") == "solana-pulse"), None)
    summary = pulse["lede"] if pulse else (
        f"{len(stories)} data stories from the Solana long tail, "
        f"generated from CoinGecko market data.")
    return {
        "generated_date": DATE,
        "fetched_at": snapshot.get("fetched_at"),
        "attribution": "Data by CoinGecko API",
        "snapshot_file": f"data/snapshot-{DATE}.json",
        "meta": {
            "snapshot_date": DATE,
            "generated_at": snapshot.get("fetched_at"),
            "sample": False,
            "notes": ("Long-tail coverage uses CoinGecko /coins/markets "
                      "pages 1-2 (ranks 1-100); page 1 alone has no "
                      "tokens under $100M market cap."),
        },
        "briefing": {
            "title": f"Daily Briefing — {DATE}",
            "summary": summary,
            "highlights": [s["headline"] for s in stories],
        },
        "archive": [
            {"id": s["id"], "type": s["type"], "headline": s["headline"],
             "date": DATE}
            for s in stories
        ],
        "stories": stories,
    }


def main():
    client = CoinGeckoClient(
        cache_dir=os.path.join(ROOT, "data", "cache"),
        cache_ttl=0,  # live fetch for the dated snapshot; cache is fallback only
    )
    # Pass 1: main endpoints, then decide which charts/details to fetch.
    snapshot = client.fetch_all()
    chart_ids, detail_ids = _pick_chart_and_detail_ids(snapshot)
    print(f"[plan] charts for {chart_ids}; details for {detail_ids}", flush=True)
    snapshot["market_charts"] = {}
    for coin_id in chart_ids:
        print(f"[fetch] market_chart 7d: {coin_id} ...", flush=True)
        snapshot["market_charts"][coin_id] = client.market_chart(coin_id, days=7)
    snapshot["coins_detail"] = {}
    for coin_id in detail_ids:
        print(f"[fetch] coin detail: {coin_id} ...", flush=True)
        snapshot["coins_detail"][coin_id] = client.coin_detail(coin_id)
    from src.coingecko_client import _utcnow_iso
    snapshot["fetch_completed_at"] = _utcnow_iso()

    _write(os.path.join(ROOT, "data", f"snapshot-{DATE}.json"),
           json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=False) + "\n")

    stories = generate_stories(snapshot)
    print(f"[stories] generated {len(stories)} stories: "
          + ", ".join(s["id"] for s in stories))
    _write(os.path.join(ROOT, "data", f"stories-{DATE}.json"), stories_json(stories))

    memos = []
    for story in stories:
        template = build_memo_template(story)
        problems = validate_template(template)
        if problems:
            print(f"[memo] WARNING {story['id']}: {problems}")
        memos.append(template)
    _write(os.path.join(ROOT, "data", f"memos-{DATE}.json"),
           json.dumps(memos, indent=2, sort_keys=True, ensure_ascii=False) + "\n")

    frontend = build_frontend_payload(snapshot, stories)
    _write(os.path.join(ROOT, "docs", "data.json"),
           json.dumps(frontend, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    print("[done] pipeline complete.")


if __name__ == "__main__":
    main()
