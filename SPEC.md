# TailTales — SPEC (Long Tail hackathon, Analytics, Data & Media track)

## Project
- Name: **TailTales — Solana Long-Tail Data Stories**
- Repo: `kjgbc/tailtales` (public; check name availability first, fall back to `kjgbc/tailtales-stories`)
- Local dir: `~/workspace/tailtales-20261207/`
- Hackathon: CoinGecko "Long Tail" × Superteam Earn, build window 2026-12-01–15
- Track: **Analytics, Data & Media** — prize 1st $3,000 / 2nd $2,000 / 3rd $1,250 USDC
- Deadline: 2026-12-15 23:59 UTC (= 2026-12-16 07:59 CST). Results 2026-12-22.
- Payout wallet (README only, never sign/connect): `CAkUtiNjF7ER7zKc27xmTLqx1L3LKfB1MsRQvnhLDtnG`
- $0 cost. No card, no paid account, no boss phone number. No make.fun tooling.

## Differentiation vs TailWatch (same hackathon, AI Agents track, repo kjgbc/tailwatch)
- TailWatch = scoring engine (Tail Score) + Blink on-demand check + daily brief.
- TailTales = **data storytelling / media**: narrative story cards with charts,
  a daily briefing stream, shareable story cards (copy text / X share link),
  story archive. NO scoring engine, NO Blink check, NO copied TailWatch code.
  Do NOT copy files from ~/workspace/bounty-content/long-tail-hackathon/ — write fresh code.
  You may read its ARCHITECTURE.md only for verified CoinGecko endpoint notes.

## CoinGecko API (keyless, no key, free tier)
- Base: `https://api.coingecko.com/api/v3`
- Keyless limit ~5 calls/min per IP — fetch sequentially, sleep 15s between calls, exponential backoff on 429, local JSON cache.
- Endpoints (verified working keyless in TailWatch PoC):
  - `GET /ping` (health)
  - `GET /coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=50&page=1&price_change_percentage=24h,7d&sparkline=true`
  - `GET /coins/{id}/market_chart?vs_currency=usd&days=7` (7d price history for charts)
  - `GET /search/trending`
  - GeckoTerminal: `GET https://api.geckoterminal.com/api/v2/networks/solana/trending_pools` (NO `?include=base_token` — that 401s)
- Attribution "Data by CoinGecko API" everywhere data is shown. Never invent numbers.
- Demo data: commit a REAL fetched snapshot `data/snapshot-2026-12-07.json` (fetched live
  2026-12-07) + generated stories `data/stories-2026-12-07.json`. Site works fully offline
  from the snapshot; "Refresh live" button tries the live API and falls back to snapshot
  with a clear label. Label snapshot date + source on every page.

## Story engine (src/stories.py, stdlib only, deterministic)
Story types, all computed from real numbers only, no invented catalysts:
1. Biggest Mover (top 24h gainer in Solana ecosystem, mcap < $100M = long tail)
2. Volume Surge (24h volume / market cap ratio outlier)
3. New Pool Spotlight (from GeckoTerminal trending pools, pool age + liquidity)
4. Solana Ecosystem Pulse (SOL price, ecosystem total mcap, gainers vs losers count)
5. Volatility Watch (largest 7d range from market_chart)
Each story: id, type, headline, lede (2–3 sentences, templated from numbers),
3 data bullets with real figures, chart series (7d prices), token mint address
(when known from GeckoTerminal relationships or /coins/{id} platforms.solana),
Solscan link, sources list, generated date. "Why it moved" = ONLY what the data
shows (e.g. "volume 3.2× its market cap"); never invent a news catalyst.

## Solana integration (src/solana_memo.py, stdlib only)
- Every token identified by its Solana mint address; story cards link to Solscan.
- Ecosystem context: SOL price + solana-ecosystem category totals from CoinGecko.
- `solana_memo.py`: builds an UNSIGNED memo-transaction template (JSON) that carries
  a story digest (headline + key figures) in a Memo-program instruction, 0 SOL moves.
  Clearly labelled "unsigned template — user signs in their own wallet". No signing,
  no keypair, no network send. Unit-tested: memo text ≤ 566 bytes, valid base58-ish
  structure checks, 0 lamports transfer.

## Static site (docs/ — GitHub Pages source, no build step, no CDN)
- `docs/index.html` + `docs/styles.css` + `docs/app.js` + `docs/data.json`
  (data.json = copy of generated stories + snapshot meta).
- Vanilla JS only. Charts drawn on `<canvas>` with hand-rolled code (no Chart.js CDN).
- Pages: hero (what it is, track, data source), story feed (cards with chart,
  headline, lede, bullets, mint + Solscan link, Copy-story + Share-on-X buttons),
  daily briefing section, story archive list, methodology + CoinGecko/Solana sections.
- Must work opened from file:// and from GitHub Pages. Responsive (mobile + desktop).
- All figures labelled with snapshot date; "Sample/live" status shown honestly.

## Tests (must pass before handoff)
- `tests/test_stories.py`: story generation on a fixed in-repo fixture (no network):
  types, headline/lede contain real numbers, no invented catalyst words, chart data
  present, determinism (same input → byte-identical output), empty-input handling.
- `tests/test_solana_memo.py`: template structure, 0 SOL, memo size limit.
- Run: `python3 -m pytest tests/ -q` or `python3 -m unittest discover -s tests -v`.
  If pytest missing, use unittest stdlib. Report exact pass counts.

## README.md (root)
Sections: title + track + prize + deadline; What it is; Live demo link
(https://kjgbc.github.io/tailtales/ — update if repo name differs); How CoinGecko
API is used (endpoint table); How Solana is used (mint addresses, Solscan, memo
template, USDC payout via Superteam Earn); How to run (python3, no deps);
How stories are generated (types + honesty rule); Screenshots (2–4, docs/screenshots/);
Attribution; License MIT; payout wallet line; "Remaining before submission"
(demo video ≤3 min, team X handles — NOT done this round, do not fake).

## Screenshots (docs/screenshots/, PNG)
- 2–4 real screenshots of the finished site via headless Chromium if available
  (check `which chromium chromium-browser google-chrome`; else Python + playwright?
  else report blocker honestly). Desktop story feed + mobile feed at minimum.
- Embed in README.

## GitHub repo + Pages
- Create public repo via /opt/hatch/bin/github MCP (create_repository, push_files).
  NEVER use gh CLI (not logged in), never ask for tokens.
- Push: README, LICENSE, .gitignore, .env.example, src/*, tests/*, data/*, docs/*.
- Enable GitHub Pages from `main` branch `/docs` folder if any MCP/API route allows;
  if not possible from this session, report it as a remaining step with exact manual
  steps (Settings → Pages → Deploy from branch → main → /docs).
- Verify pushed files by reading back at least README + docs/index.html from remote.
