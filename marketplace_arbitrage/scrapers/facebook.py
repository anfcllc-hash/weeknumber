"""
Facebook Marketplace scraper using Playwright.

First run: opens a visible browser so you can log into Facebook manually.
Subsequent runs: reuses the saved session (headless).
"""

import asyncio
import json
import re
import time
from pathlib import Path
from typing import Optional

from playwright.async_api import async_playwright, BrowserContext, Page

SESSION_DIR = Path.home() / ".marketplace_arbitrage" / "fb_session"
SESSION_DIR.mkdir(parents=True, exist_ok=True)

# Albuquerque marketplace URL
ABQ_MARKETPLACE_BASE = "https://www.facebook.com/marketplace/albuquerque"

# Facebook encodes prices and titles in JSON inside the page HTML
_PRICE_RE = re.compile(r'"__typename":"MarketplaceListing".*?"amount":"(\d+(?:\.\d+)?)"', re.DOTALL)


class FacebookMarketplaceScraper:
    def __init__(self, headless: bool = True, max_price: Optional[float] = None):
        self.headless = headless
        self.max_price = max_price

    async def _get_context(self, playwright) -> BrowserContext:
        browser = await playwright.chromium.launch_persistent_context(
            str(SESSION_DIR),
            headless=self.headless,
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            args=["--disable-blink-features=AutomationControlled"],
        )
        return browser

    async def _ensure_logged_in(self, context: BrowserContext) -> bool:
        page = await context.new_page()
        await page.goto("https://www.facebook.com/marketplace/", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(3)

        # Check if we're on the marketplace (logged in) or redirected to login
        url = page.url
        await page.close()

        if "login" in url or "checkpoint" in url:
            return False
        return True

    async def _login_flow(self, context: BrowserContext):
        """Opens a visible browser page and waits for the user to log in."""
        page = await context.new_page()
        await page.goto("https://www.facebook.com/login", wait_until="domcontentloaded")
        print("\n[Facebook] Please log into Facebook in the browser window that opened.")
        print("[Facebook] After logging in, navigate to Facebook Marketplace.")
        print("[Facebook] Press ENTER here once you are logged in and can see Marketplace listings.")
        input()
        await page.close()

    async def search(self, query: str, max_results: int = 30) -> list[dict]:
        async with async_playwright() as pw:
            context = await self._get_context(pw)

            logged_in = await self._ensure_logged_in(context)
            if not logged_in:
                print("[Facebook] Not logged in. Opening browser for manual login...")
                # Relaunch visible if we were headless
                await context.close()
                context = await pw.chromium.launch_persistent_context(
                    str(SESSION_DIR),
                    headless=False,
                    viewport={"width": 1280, "height": 900},
                    user_agent=(
                        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    ),
                )
                await self._login_flow(context)

            results = await self._scrape_search(context, query, max_results)
            await context.close()
            return results

    async def _scrape_search(self, context: BrowserContext, query: str, max_results: int) -> list[dict]:
        page = await context.new_page()

        # Build search URL for Albuquerque with optional max price filter
        params = f"?query={query.replace(' ', '%20')}&exact=false"
        if self.max_price:
            params += f"&maxPrice={int(self.max_price)}"

        url = f"{ABQ_MARKETPLACE_BASE}/search{params}"
        listings = []

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(4)

            # Scroll to load more listings
            for _ in range(3):
                await page.evaluate("window.scrollBy(0, 1500)")
                await asyncio.sleep(1.5)

            # Try structured data extraction first (FB embeds data in __data__ JSON blobs)
            listings = await self._extract_listings_from_page(page, max_results)

            if not listings:
                # Fallback: parse visible listing cards from DOM
                listings = await self._extract_listings_from_dom(page, max_results)

        except Exception as e:
            print(f"[Facebook] Error scraping '{query}': {e}")
        finally:
            await page.close()

        return listings

    async def _extract_listings_from_page(self, page: Page, max_results: int) -> list[dict]:
        """Extract listing data from FB's embedded JSON data blobs."""
        try:
            # FB inlines data in script tags
            scripts = await page.eval_on_selector_all(
                "script[type='application/json']",
                "els => els.map(e => e.textContent)"
            )

            listings = []
            seen_ids = set()

            for script in scripts:
                try:
                    data = json.loads(script)
                    self._walk_json(data, listings, seen_ids)
                    if len(listings) >= max_results:
                        break
                except (json.JSONDecodeError, TypeError):
                    continue

            return listings[:max_results]
        except Exception:
            return []

    def _walk_json(self, obj, listings: list, seen_ids: set, depth: int = 0):
        if depth > 20 or len(listings) >= 50:
            return

        if isinstance(obj, dict):
            # Look for listing nodes
            typename = obj.get("__typename", "")
            if typename in ("MarketplaceListing", "Marketplace2ItemListing"):
                listing = self._parse_listing_node(obj)
                if listing and listing.get("id") not in seen_ids:
                    seen_ids.add(listing.get("id"))
                    listings.append(listing)
                return

            for v in obj.values():
                self._walk_json(v, listings, seen_ids, depth + 1)

        elif isinstance(obj, list):
            for item in obj:
                self._walk_json(item, listings, seen_ids, depth + 1)

    def _parse_listing_node(self, node: dict) -> Optional[dict]:
        try:
            listing_id = node.get("id", "")
            title = node.get("marketplace_listing_title", "") or node.get("name", "")

            price_info = node.get("listing_price") or node.get("price") or {}
            price_str = ""
            if isinstance(price_info, dict):
                price_str = price_info.get("amount", "") or price_info.get("formatted_amount", "")
            elif isinstance(price_info, str):
                price_str = price_info

            price = self._parse_price(price_str)
            if price is None:
                return None

            location = ""
            loc_obj = node.get("location") or node.get("location_text") or {}
            if isinstance(loc_obj, dict):
                location = loc_obj.get("reverse_geocode", {}).get("city", "") or loc_obj.get("city", "")
            elif isinstance(loc_obj, str):
                location = loc_obj

            condition = node.get("condition", "") or ""
            image_url = ""
            primary_photo = node.get("primary_listing_photo") or node.get("cover_photo") or {}
            if isinstance(primary_photo, dict):
                img = primary_photo.get("image") or primary_photo.get("photo") or {}
                if isinstance(img, dict):
                    image_url = img.get("uri", "")

            listing_url = f"https://www.facebook.com/marketplace/item/{listing_id}/" if listing_id else ""

            if not title or price is None:
                return None

            return {
                "id": listing_id,
                "title": title,
                "price": price,
                "condition": condition,
                "location": location,
                "url": listing_url,
                "image_url": image_url,
                "source": "facebook_marketplace",
            }
        except Exception:
            return None

    async def _extract_listings_from_dom(self, page: Page, max_results: int) -> list[dict]:
        """Fallback: scrape visible listing cards from the DOM."""
        try:
            # Try to find listing cards via aria-label or data attributes
            cards = await page.query_selector_all("div[style*='border-radius']")
            listings = []

            for card in cards[:max_results * 3]:
                try:
                    text = await card.inner_text()
                    lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
                    if len(lines) < 2:
                        continue

                    # Look for price pattern
                    price = None
                    title = None
                    for line in lines:
                        p = self._parse_price(line)
                        if p is not None and price is None:
                            price = p
                        elif title is None and len(line) > 3 and not line.startswith("$"):
                            title = line

                    if title and price is not None:
                        listings.append({
                            "id": "",
                            "title": title,
                            "price": price,
                            "condition": "",
                            "location": "Albuquerque, NM",
                            "url": "",
                            "image_url": "",
                            "source": "facebook_marketplace",
                        })

                    if len(listings) >= max_results:
                        break
                except Exception:
                    continue

            return listings
        except Exception:
            return []

    @staticmethod
    def _parse_price(s: str) -> Optional[float]:
        if not s:
            return None
        cleaned = re.sub(r"[^\d.]", "", str(s))
        try:
            val = float(cleaned)
            return val if val > 0 else None
        except ValueError:
            return None
