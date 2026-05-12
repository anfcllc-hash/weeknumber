#!/usr/bin/env python3
"""
Marketplace Arbitrage Tool
==========================
Find items on Facebook Marketplace (Albuquerque, NM) that can be
resold on eBay for a profit.

Usage:
    python main.py "iphone 13"
    python main.py "power tools" --max-price 150 --min-profit 30
    python main.py "gaming console" --export results.csv
    python main.py --keywords keywords.txt --export results.json

Options:
    --max-price FLOAT      Maximum FB Marketplace buy price (default: no limit)
    --min-profit FLOAT     Minimum estimated gross profit to show (default: $10)
    --min-roi FLOAT        Minimum ROI % to show (default: 20%)
    --shipping FLOAT       Assumed seller-paid shipping cost (default: $10)
    --max-fb INT           Max FB listings to fetch per query (default: 30)
    --max-ebay INT         Max eBay sold listings to analyze per query (default: 25)
    --keywords FILE        File with one search query per line
    --export PATH          Export results to .csv or .json
    --detail               Show detailed breakdown for each opportunity
    --no-headless          Show browser window (useful for first-time FB login)
    --ebay-only            Skip FB scraping; just check eBay prices for queries
"""

import argparse
import asyncio
import sys
from pathlib import Path

# Allow running from the marketplace_arbitrage directory directly
sys.path.insert(0, str(Path(__file__).parent))

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from scrapers.facebook import FacebookMarketplaceScraper
from scrapers.ebay import EbayScraper
from analyzer import analyze, rank_opportunities, DEFAULT_SHIPPING_COST
import output as out_fmt

console = Console()


def build_ebay_query(fb_title: str) -> str:
    """Strip common noise words to make a cleaner eBay search query."""
    noise = {
        "selling", "for sale", "obo", "firm", "priced", "good", "great",
        "used", "like new", "excellent", "condition", "local", "pickup",
        "albuquerque", "abq", "nm", "new mexico", "price",
    }
    words = fb_title.lower().split()
    cleaned = [w for w in words if w not in noise and len(w) > 1]
    # Cap at 6 words for eBay search precision
    return " ".join(cleaned[:6])


async def run_arbitrage(
    queries: list[str],
    max_price: float | None,
    min_profit: float,
    min_roi: float,
    shipping: float,
    max_fb: int,
    max_ebay: int,
    export_path: str | None,
    show_detail: bool,
    headless: bool,
    ebay_only: bool,
):
    ebay = EbayScraper(min_sales=2)
    all_opportunities = []

    for query in queries:
        console.rule(f"[bold]Searching: [cyan]{query}[/][/]")

        fb_listings = []
        if not ebay_only:
            fb_scraper = FacebookMarketplaceScraper(headless=headless, max_price=max_price)
            with console.status(f"[cyan]Scraping Facebook Marketplace for '{query}'...[/]"):
                try:
                    fb_listings = await fb_scraper.search(query, max_results=max_fb)
                except Exception as e:
                    console.print(f"[red]Facebook scrape error: {e}[/]")

            console.print(f"  Found [bold]{len(fb_listings)}[/] FB listings")

            if not fb_listings:
                console.print(
                    "[yellow]  No FB listings found. "
                    "If this is your first run, use --no-headless to log in.[/]"
                )
                continue
        else:
            # In ebay-only mode, create a synthetic FB listing at $0 for price check
            fb_listings = [{"title": query, "price": 0, "url": "", "condition": "", "location": ""}]

        # For each FB listing, look up eBay sold prices
        opportunities = []
        analyzed = 0

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            console=console,
            transient=True,
        ) as progress:
            task = progress.add_task(
                f"Looking up eBay prices for {len(fb_listings)} listings...",
                total=len(fb_listings),
            )

            for listing in fb_listings:
                ebay_query = build_ebay_query(listing["title"])
                if not ebay_query:
                    progress.advance(task)
                    continue

                # Apply max price filter for manual keyword mode
                if max_price and not ebay_only:
                    if listing.get("price", 0) > max_price:
                        progress.advance(task)
                        continue

                ebay_stats = await ebay.async_get_price_stats(ebay_query, max_results=max_ebay)

                if ebay_stats:
                    analyzed += 1
                    opp = analyze(listing, ebay_stats, shipping_cost=shipping)
                    if opp:
                        opportunities.append(opp)

                progress.advance(task)

        ranked = rank_opportunities(opportunities, min_profit=min_profit, min_roi=min_roi)
        all_opportunities.extend(ranked)

        out_fmt.print_summary(
            ranked,
            query=query,
            total_fb_found=len(fb_listings),
            total_analyzed=analyzed,
        )

        if show_detail:
            for opp in ranked:
                out_fmt.print_detail(opp)

    # Global summary if multiple queries
    if len(queries) > 1:
        console.rule("[bold]Overall Results[/]")
        console.print(
            f"  Total profitable opportunities: [bold green]{len(all_opportunities)}[/]"
        )
        if all_opportunities:
            top = sorted(all_opportunities, key=lambda o: o.gross_profit, reverse=True)[:5]
            console.print("  [bold]Top 5 across all queries:[/]")
            for i, opp in enumerate(top, 1):
                console.print(
                    f"  {i}. [cyan]{opp.fb_title}[/] — "
                    f"buy [yellow]${opp.fb_price:.2f}[/] → "
                    f"profit [green]${opp.gross_profit:.2f}[/] ({opp.roi_pct:.0f}% ROI)"
                )
        console.print()

    if export_path and all_opportunities:
        if export_path.endswith(".json"):
            out_fmt.export_json(all_opportunities, export_path)
        else:
            out_fmt.export_csv(all_opportunities, export_path)


def main():
    parser = argparse.ArgumentParser(
        description="Find Facebook Marketplace → eBay arbitrage opportunities in Albuquerque, NM",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("query", nargs="*", help="Search query (e.g. 'iphone 13')")
    parser.add_argument("--max-price", type=float, default=None, help="Max FB buy price")
    parser.add_argument("--min-profit", type=float, default=10.0, help="Min gross profit (default: $10)")
    parser.add_argument("--min-roi", type=float, default=20.0, help="Min ROI %% (default: 20)")
    parser.add_argument("--shipping", type=float, default=DEFAULT_SHIPPING_COST, help="Estimated shipping cost (default: $10)")
    parser.add_argument("--max-fb", type=int, default=30, help="Max FB listings per query (default: 30)")
    parser.add_argument("--max-ebay", type=int, default=25, help="Max eBay sold listings per query (default: 25)")
    parser.add_argument("--keywords", type=str, default=None, help="File with one keyword per line")
    parser.add_argument("--export", type=str, default=None, help="Export to file (.csv or .json)")
    parser.add_argument("--detail", action="store_true", help="Show per-item detailed breakdown")
    parser.add_argument("--no-headless", action="store_true", help="Show browser window (needed for first FB login)")
    parser.add_argument("--ebay-only", action="store_true", help="Skip FB scraping, just check eBay prices")

    args = parser.parse_args()

    # Build query list
    queries = list(args.query)
    if args.keywords:
        kw_file = Path(args.keywords)
        if not kw_file.exists():
            console.print(f"[red]Keywords file not found: {kw_file}[/]")
            sys.exit(1)
        lines = [l.strip() for l in kw_file.read_text().splitlines() if l.strip()]
        queries.extend(lines)

    if not queries:
        parser.print_help()
        console.print("\n[red]Error: provide at least one search query or --keywords file.[/]")
        sys.exit(1)

    asyncio.run(run_arbitrage(
        queries=queries,
        max_price=args.max_price,
        min_profit=args.min_profit,
        min_roi=args.min_roi,
        shipping=args.shipping,
        max_fb=args.max_fb,
        max_ebay=args.max_ebay,
        export_path=args.export,
        show_detail=args.detail,
        headless=not args.no_headless,
        ebay_only=args.ebay_only,
    ))


if __name__ == "__main__":
    main()
