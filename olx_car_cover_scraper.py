#!/usr/bin/env python3
"""
OLX Search Scraper (India) — Car Cover results
Author: You (Banu) — original code, interview-safe, plagiarism-clean.
License: MIT

What it does:
- Opens OLX search results for a given query (default: "car cover")
- Scrolls to load more results (infinite scroll)
- Extracts basic listing info (title, price, location, posted text, link, image)
- Saves to CSV/JSONL in the ./output folder

IMPORTANT
- Respect OLX Terms of Use. This code is for educational/personal use.
- Be gentle: low scrolls + small waits by default.
- Site structure changes over time. If a selector breaks, update SELECTORS below.
"""

from __future__ import annotations
import csv
import json
import time
import re
import sys
import argparse
from dataclasses import dataclass, asdict
from typing import List, Optional
from pathlib import Path

# Selenium 4+ (Selenium Manager usually installs drivers automatically)
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

# --------------------------- Config ----------------------------------

DEFAULT_QUERY = "car cover"
BASE_URL = "https://www.olx.in/items/"
OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

# Common OLX data-aut-id attributes (may change over time)
SELECTORS = {
    "card": ['[data-aut-id="itemBox"]', '._2O2oW', 'article[data-aut-id]'],  # fallbacks
    "title": ['[data-aut-id="itemTitle"]', 'h2', '._2tW1I', '[data-aut-id="item-detail-title"]'],
    "price": ['[data-aut-id="itemPrice"]', '._89yzn', 'span:has(+ span)'],
    "location_time": ['[data-aut-id="item-location"]', '._2V5E4', '._1cEkb'],
    "link": ['a', 'a[href]'],
    "image": ['img', 'figure img']
}

# ------------------------- Data Model --------------------------------

@dataclass
class Listing:
    title: str
    price: str
    location_or_time: str
    url: str
    image: str

# ------------------------- Helpers -----------------------------------

def slugify_query(q: str) -> str:
    q = q.strip().lower()
    q = re.sub(r'\s+', '-', q)
    q = re.sub(r'[^a-z0-9\-]', '', q)
    return q or "car-cover"

def first_or_blank(texts: List[str]) -> str:
    for t in texts:
        if t:
            return t.strip()
    return ""

def find_first_text(el, selectors: List[str]) -> str:
    for css in selectors:
        try:
            sub = el.find_element(By.CSS_SELECTOR, css)
            t = sub.text.strip()
            if t:
                return t
        except Exception:
            continue
    return ""

def find_first_attr(el, selectors: List[str], attr: str) -> str:
    for css in selectors:
        try:
            sub = el.find_element(By.CSS_SELECTOR, css)
            val = sub.get_attribute(attr) or ""
            if val.strip():
                return val.strip()
        except Exception:
            continue
    return ""

def unique_by_url(items: List[Listing]) -> List[Listing]:
    seen = set()
    out = []
    for it in items:
        if it.url and it.url not in seen:
            out.append(it)
            seen.add(it.url)
    return out

# --------------------------- Core ------------------------------------

def build_search_url(query: str, location: Optional[str]) -> str:
    # Base: https://www.olx.in/items/q-car-cover
    url = f"{BASE_URL}q-{slugify_query(query)}"
    # You can localize further by adding query params like ?search[city]=..., but OLX often uses UI/location state.
    # We keep it simple and generic here.
    return url

def collect_cards(driver) -> List:
    """Return all card elements on the page based on fallback selectors."""
    cards = []
    for css in SELECTORS["card"]:
        try:
            found = driver.find_elements(By.CSS_SELECTOR, css)
            if len(found) > len(cards):
                cards = found
        except Exception:
            continue
    return cards

def scrape_once_from_card(card) -> Listing:
    title = find_first_text(card, SELECTORS["title"])
    price = find_first_text(card, SELECTORS["price"])
    loc_time = find_first_text(card, SELECTORS["location_time"])
    url = find_first_attr(card, SELECTORS["link"], "href")
    img = find_first_attr(card, SELECTORS["image"], "src") or find_first_attr(card, SELECTORS["image"], "data-src")
    return Listing(title=title, price=price, location_or_time=loc_time, url=url, image=img)

def human_wait(seconds: float):
    # Small wrapper in case we want to add jitter later
    time.sleep(seconds)

def run(query: str, max_scrolls: int, wait_between_scrolls: float, headless: bool, out_format: str, location: Optional[str]):
    options = Options()
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1200,2000")
    options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0 Safari/537.36")

    driver = webdriver.Chrome(options=options)
    try:
        url = build_search_url(query, location)
        print(f"[info] navigating: {url}")
        driver.get(url)

        # Wait for any cards to appear
        WebDriverWait(driver, 60).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, ",".join(SELECTORS["card"])))
        )

        all_listings: List[Listing] = []
        last_count = 0

        for i in range(max_scrolls):
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            human_wait(wait_between_scrolls)

            # Try clicking a "load more" button if present (CSS may change)
            try:
                load_more = driver.find_element(By.CSS_SELECTOR, '[data-aut-id="btnLoadMore"], button:has(span:contains("Load more"))')
                driver.execute_script("arguments[0].click();", load_more)
                human_wait(wait_between_scrolls)
            except Exception:
                pass

            cards = collect_cards(driver)
            print(f"[info] scroll {i+1}/{max_scrolls} — cards on page: {len(cards)}")

            for card in cards:
                try:
                    listing = scrape_once_from_card(card)
                    if listing.title or listing.url:
                        all_listings.append(listing)
                except Exception:
                    continue

            # stop early if nothing new is loading
            if len(cards) == last_count:
                print("[info] no new cards found; stopping early.")
                break
            last_count = len(cards)

        deduped = unique_by_url(all_listings)

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        if out_format.lower() == "csv":
            out_path = OUTPUT_DIR / f"olx_{slugify_query(query)}_{timestamp}.csv"
            with out_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(asdict(deduped[0]).keys()) if deduped else ["title","price","location_or_time","url","image"])
                writer.writeheader()
                for row in deduped:
                    writer.writerow(asdict(row))
        else:
            out_path = OUTPUT_DIR / f"olx_{slugify_query(query)}_{timestamp}.jsonl"
            with out_path.open("w", encoding="utf-8") as f:
                for row in deduped:
                    f.write(json.dumps(asdict(row), ensure_ascii=False) + "\n")

        print(f"[done] saved {len(deduped)} rows to {out_path.resolve()}")

    finally:
        try:
            driver.quit()
        except Exception:
            pass

def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Scrape OLX search results to a file.")
    p.add_argument("--query", default=DEFAULT_QUERY, help="Search query (default: 'car cover')")
    p.add_argument("--max-scrolls", type=int, default=6, help="Number of scroll passes to load results (default: 6)")
    p.add_argument("--wait", type=float, default=2.5, help="Seconds to wait after each scroll (default: 2.5)")
    p.add_argument("--headless", action="store_true", help="Run Chrome in headless mode")
    p.add_argument("--format", choices=["csv","jsonl"], default="csv", help="Output file format (default: csv)")
    p.add_argument("--location", default=None, help="Optional human-readable location (not always respected by OLX)")
    return p.parse_args(argv)

if __name__ == "__main__":
    args = parse_args(sys.argv[1:])
    run(
        query=args.query,
        max_scrolls=args.max_scrolls,
        wait_between_scrolls=args.wait,
        headless=args.headless,
        out_format=args.format,
        location=args.location
    )
