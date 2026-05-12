"""
Formats arbitrage results for terminal output and optional CSV/JSON export.
"""

import csv
import json
from pathlib import Path
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich import box

from analyzer import ArbitrageOpportunity

console = Console()


def _fmt_usd(v: float) -> str:
    return f"${v:,.2f}"


def _profit_color(profit: float) -> str:
    if profit >= 50:
        return "bold green"
    if profit >= 20:
        return "green"
    if profit >= 0:
        return "yellow"
    return "red"


def print_summary(
    opportunities: list[ArbitrageOpportunity],
    query: str,
    total_fb_found: int,
    total_analyzed: int,
):
    console.print()
    console.rule(f"[bold cyan]Marketplace Arbitrage Results — {query}[/]")
    console.print(
        f"  FB listings found: [bold]{total_fb_found}[/]  |  "
        f"Analyzed: [bold]{total_analyzed}[/]  |  "
        f"Profitable: [bold green]{len(opportunities)}[/]"
    )
    console.print()

    if not opportunities:
        console.print("[yellow]No profitable opportunities found for this search.[/]")
        return

    table = Table(
        box=box.ROUNDED,
        show_header=True,
        header_style="bold white on dark_blue",
        row_styles=["", "dim"],
        expand=True,
    )

    table.add_column("#", style="dim", width=3, justify="right", no_wrap=True)
    table.add_column("FB Listing Title", ratio=3, no_wrap=False)
    table.add_column("FB Price", justify="right", ratio=1, no_wrap=True)
    table.add_column("eBay Median\n(sold)", justify="right", ratio=1, no_wrap=True)
    table.add_column("eBay\nSales", justify="center", width=6, no_wrap=True)
    table.add_column("eBay Fees", justify="right", ratio=1, no_wrap=True)
    table.add_column("Ship", justify="right", width=8, no_wrap=True)
    table.add_column("Net Profit", justify="right", ratio=1, no_wrap=True)
    table.add_column("ROI", justify="right", width=6, no_wrap=True)

    for i, opp in enumerate(opportunities, 1):
        color = _profit_color(opp.gross_profit)
        table.add_row(
            str(i),
            opp.fb_title[:45],
            _fmt_usd(opp.fb_price),
            _fmt_usd(opp.ebay_median_price),
            str(opp.ebay_sold_count),
            _fmt_usd(opp.ebay_fees),
            _fmt_usd(opp.shipping_cost),
            Text(_fmt_usd(opp.gross_profit), style=color),
            Text(f"{opp.roi_pct:.0f}%", style=color),
        )

    console.print(table)
    console.print()

    # Top pick callout
    best = opportunities[0]
    console.print(
        f"[bold]Best pick:[/] [cyan]{best.fb_title}[/]"
        f" — buy for [yellow]{_fmt_usd(best.fb_price)}[/]"
        f", estimated profit [bold green]{_fmt_usd(best.gross_profit)}[/]"
        f" ({best.roi_pct:.0f}% ROI)"
    )
    if best.fb_url:
        console.print(f"  [dim]Listing:[/] {best.fb_url}")
    console.print()


def print_detail(opp: ArbitrageOpportunity):
    console.rule(f"[cyan]{opp.fb_title}[/]")
    console.print(f"  [bold]FB Price:[/]           {_fmt_usd(opp.fb_price)}")
    console.print(f"  [bold]FB Condition:[/]       {opp.fb_condition or 'Not specified'}")
    console.print(f"  [bold]FB Location:[/]        {opp.fb_location}")
    if opp.fb_url:
        console.print(f"  [bold]FB URL:[/]             {opp.fb_url}")
    console.print()
    console.print(f"  [bold]eBay Median Sold:[/]   {_fmt_usd(opp.ebay_median_price)}")
    console.print(f"  [bold]eBay Price Range:[/]   {_fmt_usd(opp.ebay_low_price)} – {_fmt_usd(opp.ebay_high_price)}")
    console.print(f"  [bold]eBay Sales Count:[/]   {opp.ebay_sold_count}")
    console.print()
    console.print(f"  [bold]Estimated Shipping:[/] {_fmt_usd(opp.shipping_cost)}")
    console.print(f"  [bold]eBay Fees (13.25%):[/] {_fmt_usd(opp.ebay_fees)}")
    console.print(f"  [bold]Total Cost:[/]         {_fmt_usd(opp.fb_price + opp.shipping_cost)}")
    console.print(f"  [bold]Net Revenue:[/]        {_fmt_usd(opp.net_revenue)}")
    profit_color = _profit_color(opp.gross_profit)
    console.print(
        f"  [bold]Gross Profit:[/]      [{profit_color}]{_fmt_usd(opp.gross_profit)}[/]"
        f"  ([{profit_color}]{opp.roi_pct:.1f}% ROI[/])"
    )
    console.print()


def export_csv(opportunities: list[ArbitrageOpportunity], path: str):
    out = Path(path)
    if not opportunities:
        console.print(f"[yellow]No opportunities to export.[/]")
        return

    rows = [o.to_dict() for o in opportunities]
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    console.print(f"[green]Exported {len(opportunities)} opportunities → {out.resolve()}[/]")


def export_json(opportunities: list[ArbitrageOpportunity], path: str):
    out = Path(path)
    rows = [o.to_dict() for o in opportunities]
    with out.open("w") as f:
        json.dump(rows, f, indent=2)
    console.print(f"[green]Exported {len(opportunities)} opportunities → {out.resolve()}[/]")
