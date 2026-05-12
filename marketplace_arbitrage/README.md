# Marketplace Arbitrage Tool

Scans **Facebook Marketplace in Albuquerque, NM** for items that can be resold on **eBay** for a profit. It compares FB buy prices against real eBay *sold* listing data, deducts eBay fees and shipping, and ranks opportunities by gross profit.

## How It Works

1. **Scrape FB Marketplace** — Playwright drives a Chromium browser to search Albuquerque listings for your keyword(s).
2. **Look up eBay sold prices** — For each FB listing, the tool searches eBay completed/sold listings and computes median, mean, low, and high sale prices.
3. **Calculate profit** — Applies eBay's 13.25% final value fee + $0.30/order, subtracts your estimated shipping cost, and shows net profit and ROI.
4. **Rank & display** — Results are sorted by gross profit; you can export to CSV or JSON.

## Fee Model

| Item | Rate |
|---|---|
| eBay Final Value Fee | 13.25% of sale price |
| eBay Per-Order Fee | $0.30 |
| Shipping (default estimate) | $10.00 |

> Adjust `--shipping` to match your actual shipping costs (or `0` for buyer-pays / local delivery scenarios).

## Setup

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Install Playwright's Chromium browser
playwright install chromium
```

## First Run (Facebook Login)

Facebook Marketplace requires a logged-in account. On first use, pass `--no-headless` so you can log in manually — the session is saved and reused automatically afterward.

```bash
cd marketplace_arbitrage
python main.py "iphone 13" --no-headless
```

Log in when the browser opens, navigate to Marketplace, then press **ENTER** in the terminal.

## Usage

```bash
# Basic search
python main.py "iphone 13"

# Multiple keywords
python main.py "macbook" "power tools" "guitar"

# Cap what you're willing to spend on FB; require at least $40 profit, 30% ROI
python main.py "gaming console" --max-price 200 --min-profit 40 --min-roi 30

# Assume you'll ship items yourself (flat $12)
python main.py "camera" --shipping 12

# Bulk search from a keywords file; export results
python main.py --keywords keywords_example.txt --export results.csv

# Just check eBay prices for a term (no FB scrape)
python main.py "dewalt drill" --ebay-only

# Show a detailed per-item breakdown
python main.py "tablet" --detail

# Export to JSON
python main.py "air fryer" --export results.json
```

## All Options

| Flag | Default | Description |
|---|---|---|
| `--max-price FLOAT` | no limit | Max FB Marketplace buy price |
| `--min-profit FLOAT` | $10 | Minimum gross profit to display |
| `--min-roi FLOAT` | 20% | Minimum ROI % to display |
| `--shipping FLOAT` | $10 | Estimated seller-paid shipping cost |
| `--max-fb INT` | 30 | Max FB listings to fetch per query |
| `--max-ebay INT` | 25 | Max eBay sold listings per query |
| `--keywords FILE` | — | File with one search term per line |
| `--export PATH` | — | Export results to `.csv` or `.json` |
| `--detail` | off | Show detailed breakdown per item |
| `--no-headless` | off | Show browser window (needed for first FB login) |
| `--ebay-only` | off | Skip FB scraping; just check eBay prices |

## Output Example

```
━━━━━━ Marketplace Arbitrage Results — iphone 13 ━━━━━━
  FB listings found: 28  |  Analyzed: 21  |  Profitable: 6

╭───┬──────────────────────────────┬──────────┬────────────┬────────────┬──────────┬──────────┬───────────┬───────╮
│ # │ FB Listing Title             │ FB Price │ eBay Median│ eBay Sales │ eBay Fees│ Ship Est.│ Net Profit│  ROI% │
├───┼──────────────────────────────┼──────────┼────────────┼────────────┼──────────┼──────────┼───────────┼───────┤
│ 1 │ iPhone 13 128GB Unlocked     │  $250.00 │    $380.00 │         42 │   $50.65 │   $10.00 │    $69.35 │   26% │
│ 2 │ iPhone 13 Pro - cracked back │  $180.00 │    $290.00 │         31 │   $38.75 │   $10.00 │    $61.25 │   32% │
╰───┴──────────────────────────────┴──────────┴────────────┴────────────┴──────────┴──────────┴───────────┴───────╯

Best pick: iPhone 13 128GB Unlocked — buy for $250.00, estimated profit $69.35 (26% ROI)
```

## Notes & Limitations

- **Facebook ToS**: Automated scraping of Facebook may violate their Terms of Service. Use responsibly and for personal research only.
- **eBay prices are estimates**: Median sold price from recent completed listings. Actual sale price varies by listing quality, timing, and competition.
- **Condition matters**: A "used" FB item listed at $100 might only match eBay sold prices for similar condition. Always inspect items before buying.
- **Shipping costs vary widely**: Electronics ship cheaply; furniture does not. Override `--shipping` per search to get accurate numbers.
- **Session persistence**: FB login is saved in `~/.marketplace_arbitrage/fb_session/`. Delete this folder to reset the session.
