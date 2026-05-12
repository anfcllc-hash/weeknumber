"""
eBay sold/completed listings scraper.

Uses Playwright (headless Chromium) to bypass bot detection, then parses
the HTML with BeautifulSoup. Falls back to plain requests if Playwright
is unavailable.
"""

import asyncio
import re
import random
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup

EBAY_SEARCH_URL = "https://www.ebay.com/sch/i.html"

_USER_AGENTS = [
    (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
    ),
]


def _build_url(query: str, max_results: int) -> str:
    encoded = query.replace(" ", "+")
    ipg = min(max_results, 60)
    return (
        f"{EBAY_SEARCH_URL}"
        f"?_nkw={encoded}&LH_Complete=1&LH_Sold=1&_ipg={ipg}&_sop=13"
    )


class EbayScraper:
    """
    Scrapes eBay sold/completed listings for price data.

    Uses a shared Playwright browser context (passed in or auto-created)
    for the lifetime of the scraper to amortize browser startup cost.
    """

    def __init__(self, min_sales: int = 2):
        self.min_sales = min_sales
        self._pw_context = None   # set externally if sharing a browser

    # ------------------------------------------------------------------
    # Public API (synchronous wrapper — usable without async callers)
    # ------------------------------------------------------------------

    def get_price_stats(self, query: str, max_results: int = 25) -> Optional[dict]:
        """Blocking wrapper around async_get_price_stats."""
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Already inside an event loop (called from async context)
                # Caller should use async_get_price_stats directly
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(1) as pool:
                    future = pool.submit(asyncio.run, self.async_get_price_stats(query, max_results))
                    return future.result(timeout=60)
            else:
                return loop.run_until_complete(self.async_get_price_stats(query, max_results))
        except Exception as e:
            print(f"[eBay] get_price_stats failed for '{query}': {e}")
            return None

    # ------------------------------------------------------------------
    # Async API
    # ------------------------------------------------------------------

    async def async_get_price_stats(self, query: str, max_results: int = 25) -> Optional[dict]:
        sold = await self._async_get_sold_prices(query, max_results)
        prices = [s["price"] for s in sold if s.get("price")]

        if len(prices) < self.min_sales:
            return None

        prices.sort()
        n = len(prices)
        median = prices[n // 2] if n % 2 else (prices[n // 2 - 1] + prices[n // 2]) / 2
        mean = sum(prices) / n

        return {
            "query": query,
            "median": round(median, 2),
            "mean": round(mean, 2),
            "low": round(prices[0], 2),
            "high": round(prices[-1], 2),
            "count": n,
            "listings": sold,
        }

    async def _async_get_sold_prices(self, query: str, max_results: int) -> list[dict]:
        url = _build_url(query, max_results)

        # Try Playwright first (handles JS/cookies/bot-checks)
        html = await self._fetch_with_playwright(url)

        # Fall back to requests if Playwright failed
        if not html:
            html = self._fetch_with_requests(url)

        if not html:
            return []

        return self._parse_results(html, max_results)

    async def _fetch_with_playwright(self, url: str) -> Optional[str]:
        try:
            from playwright.async_api import async_playwright
            async with async_playwright() as pw:
                browser = await pw.chromium.launch(
                    headless=True,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--ignore-certificate-errors",
                    ],
                )
                ctx = await browser.new_context(
                    user_agent=random.choice(_USER_AGENTS),
                    viewport={"width": 1280, "height": 800},
                    locale="en-US",
                )
                page = await ctx.new_page()

                # Mask webdriver flag
                await page.add_init_script(
                    "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
                )

                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(random.uniform(1.5, 3.0))

                html = await page.content()
                await browser.close()
                return html
        except Exception as e:
            print(f"[eBay] Playwright fetch failed: {e}")
            return None

    def _fetch_with_requests(self, url: str) -> Optional[str]:
        headers = {
            "User-Agent": random.choice(_USER_AGENTS),
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,image/avif,image/webp,*/*;q=0.8"
            ),
            "Referer": "https://www.ebay.com/",
            "Upgrade-Insecure-Requests": "1",
        }
        try:
            resp = requests.get(url, headers=headers, timeout=20)
            resp.raise_for_status()
            time.sleep(random.uniform(0.5, 1.5))
            return resp.text
        except Exception as e:
            print(f"[eBay] requests fetch failed: {e}")
            return None

    # ------------------------------------------------------------------
    # HTML Parsing
    # ------------------------------------------------------------------

    def _parse_results(self, html: str, max_results: int) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        listings = []

        items = soup.select("li.s-item")
        for item in items:
            if len(listings) >= max_results:
                break
            parsed = self._parse_item(item)
            if parsed:
                listings.append(parsed)

        return listings

    def _parse_item(self, item) -> Optional[dict]:
        try:
            title_el = item.select_one(".s-item__title")
            if not title_el:
                return None
            title = title_el.get_text(strip=True)
            if title.lower() in ("shop on ebay", ""):
                return None

            price_el = item.select_one(".s-item__price")
            if not price_el:
                return None
            price = self._parse_price(price_el.get_text(strip=True))
            if price is None:
                return None

            sold_date_el = item.select_one(".s-item__ended-date, .s-item__listingDate")
            sold_date = sold_date_el.get_text(strip=True) if sold_date_el else ""

            shipping_el = item.select_one(".s-item__shipping")
            shipping = self._parse_shipping(
                shipping_el.get_text(strip=True) if shipping_el else ""
            )

            link_el = item.select_one("a.s-item__link")
            url = (link_el.get("href", "") or "").split("?")[0] if link_el else ""

            cond_el = item.select_one(".SECONDARY_INFO, .s-item__subtitle")
            condition = cond_el.get_text(strip=True) if cond_el else ""

            return {
                "title": title,
                "price": price,
                "shipping": shipping,
                "total": round(price + (shipping or 0), 2),
                "sold_date": sold_date,
                "condition": condition,
                "url": url,
            }
        except Exception:
            return None

    @staticmethod
    def _parse_price(text: str) -> Optional[float]:
        if not text:
            return None
        text = text.split(" to ")[0]
        cleaned = re.sub(r"[^\d.]", "", text)
        try:
            val = float(cleaned)
            return val if val > 0 else None
        except ValueError:
            return None

    @staticmethod
    def _parse_shipping(text: str) -> Optional[float]:
        if not text:
            return None
        if "free" in text.lower():
            return 0.0
        cleaned = re.sub(r"[^\d.]", "", text)
        try:
            val = float(cleaned)
            return val if val >= 0 else None
        except ValueError:
            return None
