# TailTales — Solana Long-Tail Data Stories

**CoinGecko "Long Tail" × Superteam Earn hackathon · Track: Analytics, Data & Media**

| | |
|---|---|
| 🥇 1st place | **$3,000 USDC** |
| 🥈 2nd place | **$2,000 USDC** |
| 🥉 3rd place | **$1,250 USDC** |
| ⏰ Deadline | **2026-12-15 23:59 UTC** (= 2026-12-16 07:59 CST) |
| 📣 Results | 2026-12-22 |
| 🌐 Live demo | https://kjgbc.github.io/tailtales/ |

> Live demo: https://kjgbc.github.io/tailtales/ — GitHub Pages is enabled from
> the `main` branch `/docs` folder at submission time; until then the site
> runs locally from `docs/` (see "How to run").

## What it is

TailTales turns raw CoinGecko market data on Solana long-tail tokens into
**readable data stories**: narrative story cards with 7-day price charts, a
daily briefing stream, and a story archive — built for people who want to
understand *what actually happened* in the long tail, not just stare at a
ticker list.

- **Story feed** — each card has a headline, a 2–3 sentence lede, three data
  bullets with real figures, a 7-day price chart, the token's Solana mint
  address, a Solscan link, and Copy-story / Share-on-X buttons.
- **Daily briefing** — the day's stories in one stream.
- **Story archive** — past days' stories, browsable.
- **Methodology** — exactly how every number is produced, in the open.

TailTales is a **data-storytelling / media** project. It has no scoring
engine and no on-demand token checker — that is the sibling project
[TailWatch](https://github.com/kjgbc/tailwatch) (AI Agents track). The two
share no code.

## How CoinGecko API is used

All market data comes from the **CoinGecko API (keyless, free tier)** —
no API key, no account, no paid plan. The free tier allows roughly
5 calls/minute per IP, so the fetcher runs sequentially, sleeps 15 s between
calls, backs off exponentially on HTTP 429, and caches results locally as JSON.

| Endpoint | Used for |
|---|---|
| `GET /api/v3/ping` | API health check |
| `GET /api/v3/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=50&page=1&price_change_percentage=24h,7d&sparkline=true` | Solana-ecosystem token list: price, market cap, 24 h / 7 d change, 24 h volume |
| `GET /api/v3/coins/{id}/market_chart?vs_currency=usd&days=7` | 7-day price history for story charts |
| `GET /api/v3/search/trending` | Trending coins context |
| `GET https://api.geckoterminal.com/api/v2/networks/solana/trending_pools` | New-pool spotlight (GeckoTerminal; no `?include=base_token` — that returns 401) |

**Snapshot-first design:** the site ships with a real fetched snapshot
(`data/snapshot-2026-12-07.json`, fetched live 2026-12-07 01:19 UTC) and generated
stories (`data/stories-2026-12-07.json`). The site works fully offline from
the snapshot. A live refresh falls back to the snapshot with a clear label
when the API is unreachable. Every figure on every page is labelled with
its snapshot date and source. **No numbers are invented.**

## How Solana is used

- **Mint addresses:** every token in a story is identified by its Solana mint
  address (from GeckoTerminal relationships or CoinGecko
  `/coins/{id}` `platforms.solana`), and each story card links out to
  [Solscan](https://solscan.io/) for on-chain verification.
- **Ecosystem context:** SOL price and Solana-ecosystem category totals come
  from CoinGecko and anchor the "Solana Ecosystem Pulse" story.
- **Memo template:** `src/solana_memo.py` builds an **unsigned**
  memo-transaction template (JSON) that carries a story digest — headline +
  key figures — in a Memo-program instruction. **0 SOL moves.** It is clearly
  labelled *"unsigned template — user signs in their own wallet"*. No
  signing, no keypair, no network send. Unit-tested: memo text ≤ 566 bytes,
  valid base58-ish structure checks, 0 lamports transfer.
- **Payout:** hackathon prizes are paid in **USDC via Superteam Earn**.
  Payout wallet (recorded here for the submission form only — never used to
  sign or connect anything):

  `CAkUtiNjF7ER7zKc27xmTLqx1L3LKfB1MsRQvnhLDtnG`

## How to run

No dependencies. Python 3 standard library only.

```bash
# run the tests (28 tests, stdlib unittest — pytest is not installed here)
python3 -m unittest discover -s tests -v

# regenerate stories + docs/data.json from a fresh live fetch
# (respects the keyless rate limit: >= 15 s between calls, backoff on 429)
python3 src/generate.py

# serve the site locally
python3 -m http.server --directory docs 8000
# then open http://localhost:8000
```

The static site (`docs/`) runs from any static host or GitHub Pages — vanilla
JS only, hand-rolled `<canvas>` charts, no build step, no CDN. Serve it over
HTTP (see above); browsers block the local `data.json` fetch from `file://`,
and the page says so plainly if you try.

## How stories are generated

`src/stories.py` is deterministic (same input → byte-identical output) and
stdlib-only. Five story types, all computed from real numbers only:

1. **Biggest Mover** — top 24 h gainer in the Solana ecosystem with market
   cap under $100M (the long tail).
2. **Volume Surge** — 24 h volume / market-cap ratio outlier.
3. **New Pool Spotlight** — from GeckoTerminal trending pools (pool age +
   liquidity).
4. **Solana Ecosystem Pulse** — SOL price, ecosystem total market cap,
   gainers vs. losers count.
5. **Volatility Watch** — largest 7-day range from `market_chart` data.

Each story carries: id, type, headline, lede (2–3 sentences, templated from
numbers), 3 data bullets with real figures, chart series (7-day prices),
token mint address (when known), Solscan link, sources list, generated date.

**Honesty rule:** "Why it moved" states **only what the data shows**
(e.g. "volume 3.2× its market cap"). A news catalyst is never invented.
If the data doesn't explain a move, the story says so.

## Screenshots

Real screenshots of the finished site, taken 2026-12-07 with headless
Chromium from the local `docs/` build (snapshot 2026-12-07, 5 stories).

Desktop — hero, daily briefing and first story cards:

![TailTales desktop — hero and daily briefing](docs/screenshots/desktop-feed.png)

Desktop — full page (story feed, archive, methodology):

![TailTales desktop — full page](docs/screenshots/desktop-full.png)

Mobile — hero, briefing and story feed:

![TailTales mobile — story feed](docs/screenshots/mobile-feed.png)

## Attribution

- Market data: **Data by [CoinGecko API](https://www.coingecko.com/en/api)**
  and [GeckoTerminal](https://www.geckoterminal.com/).
- Built for the CoinGecko "Long Tail" × Superteam Earn hackathon
  (build window 2026-12-01–15).

## License

MIT — see [LICENSE](LICENSE). Copyright 2026 kjgbc.

## Remaining before submission

- [ ] **Demo video (≤ 3 minutes)** — not made in this round. No link exists;
  do not treat any video link as real until it is recorded and uploaded.
- [ ] **Team X (Twitter) handle(s)** — to be filled in by the team at
  submission time.
- [ ] Superteam Earn submission (form + demo link + video link).
- [ ] GitHub Pages enabled from `main` branch `/docs` folder, if not already
  on (Settings → Pages → Deploy from branch → `main` → `/docs`).
