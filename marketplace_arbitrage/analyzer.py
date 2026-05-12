"""
Profit analyzer: computes estimated net profit for Facebook → eBay flips.

Fee model (as of 2024):
  eBay final value fee:  13.25% of sale price + $0.30 per order
  eBay fee cap:          $750 per transaction (rarely hit for typical flips)
  PayPal/managed payments are included in the FVF above.
  Shipping (seller pays): estimated flat $10 if not specified; set to 0 for
    local pickup / buyer-pays scenarios.
"""

from dataclasses import dataclass, field
from typing import Optional


EBAY_FVF_RATE = 0.1325        # 13.25% final value fee
EBAY_FVF_FIXED = 0.30         # $0.30 per order
EBAY_FVF_CAP = 750.0
DEFAULT_SHIPPING_COST = 10.0  # assumed seller-paid shipping if unknown


@dataclass
class ArbitrageOpportunity:
    # Facebook Marketplace side
    fb_title: str
    fb_price: float
    fb_url: str
    fb_condition: str
    fb_location: str

    # eBay pricing data
    ebay_query: str
    ebay_median_price: float
    ebay_mean_price: float
    ebay_low_price: float
    ebay_high_price: float
    ebay_sold_count: int

    # Costs
    shipping_cost: float = DEFAULT_SHIPPING_COST

    # Derived fields (computed in __post_init__)
    ebay_fees: float = field(init=False)
    net_revenue: float = field(init=False)
    gross_profit: float = field(init=False)
    roi_pct: float = field(init=False)
    profit_margin_pct: float = field(init=False)

    def __post_init__(self):
        sale = self.ebay_median_price
        raw_fee = sale * EBAY_FVF_RATE + EBAY_FVF_FIXED
        self.ebay_fees = round(min(raw_fee, EBAY_FVF_CAP), 2)
        self.net_revenue = round(sale - self.ebay_fees, 2)
        total_cost = self.fb_price + self.shipping_cost
        self.gross_profit = round(self.net_revenue - total_cost, 2)
        self.roi_pct = round((self.gross_profit / total_cost) * 100, 1) if total_cost > 0 else 0.0
        self.profit_margin_pct = round((self.gross_profit / sale) * 100, 1) if sale > 0 else 0.0

    def is_profitable(self, min_profit: float = 10.0, min_roi: float = 20.0) -> bool:
        return self.gross_profit >= min_profit and self.roi_pct >= min_roi

    def to_dict(self) -> dict:
        return {
            "fb_title": self.fb_title,
            "fb_price": self.fb_price,
            "fb_url": self.fb_url,
            "fb_condition": self.fb_condition,
            "fb_location": self.fb_location,
            "ebay_query": self.ebay_query,
            "ebay_median_price": self.ebay_median_price,
            "ebay_sold_count": self.ebay_sold_count,
            "shipping_cost": self.shipping_cost,
            "ebay_fees": self.ebay_fees,
            "net_revenue": self.net_revenue,
            "gross_profit": self.gross_profit,
            "roi_pct": self.roi_pct,
            "profit_margin_pct": self.profit_margin_pct,
        }


def analyze(
    fb_listing: dict,
    ebay_stats: dict,
    shipping_cost: float = DEFAULT_SHIPPING_COST,
) -> Optional[ArbitrageOpportunity]:
    """
    Given one FB listing and eBay price stats, return an ArbitrageOpportunity
    or None if data is insufficient.
    """
    if not fb_listing or not ebay_stats:
        return None

    fb_price = fb_listing.get("price")
    if fb_price is None or fb_price <= 0:
        return None

    median = ebay_stats.get("median")
    if median is None or median <= 0:
        return None

    return ArbitrageOpportunity(
        fb_title=fb_listing.get("title", ""),
        fb_price=float(fb_price),
        fb_url=fb_listing.get("url", ""),
        fb_condition=fb_listing.get("condition", ""),
        fb_location=fb_listing.get("location", "Albuquerque, NM"),
        ebay_query=ebay_stats.get("query", ""),
        ebay_median_price=float(median),
        ebay_mean_price=float(ebay_stats.get("mean", median)),
        ebay_low_price=float(ebay_stats.get("low", median)),
        ebay_high_price=float(ebay_stats.get("high", median)),
        ebay_sold_count=int(ebay_stats.get("count", 0)),
        shipping_cost=shipping_cost,
    )


def rank_opportunities(
    opportunities: list[ArbitrageOpportunity],
    min_profit: float = 10.0,
    min_roi: float = 20.0,
) -> list[ArbitrageOpportunity]:
    """Filter and sort opportunities by gross profit descending."""
    profitable = [o for o in opportunities if o.is_profitable(min_profit, min_roi)]
    profitable.sort(key=lambda o: o.gross_profit, reverse=True)
    return profitable
