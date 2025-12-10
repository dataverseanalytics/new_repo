from playwright.sync_api import sync_playwright
import sys
import json
from datetime import datetime, timedelta
from urllib.parse import urljoin
from config.db_config import db

# Flag to enable immediate parsing (set by pipeline)
IMMEDIATE_PARSE = False
PARSE_CALLBACK = None
BROWSER_CONTEXT = None  # Shared browser context for parsing

BASE_URL = "https://www.ptinews.com"
PRESS_RELEASES_URL = "https://www.ptinews.com/press-releases"
ARTICLE_SELECTOR = "body app-root app-press-releases section div div.col-md-4 > a"
NEXT_BUTTON_SELECTOR = "body app-root app-press-releases section pagination-controls li.pagination-next"

# Keywords to detect competitors inside PTI article pages
COMPETITOR_KEYWORDS = [
    "PR Newswire",
    "Businesswire India",
    "HT Syndication",
    "Newsvoir",
    "PNN",
    "Asianet",
]

import re


def parse_date_limit(date_limit_str):
    """Parse date limit string like '1day', '1week', '2month', '1year' and return cutoff datetime."""
    if not date_limit_str:
        return None
    
    match = re.match(r'^(\d+)(day|week|month|year)s?$', date_limit_str.lower())
    if not match:
        return None
    
    value = int(match.group(1))
    unit = match.group(2)
    
    now = datetime.now()
    if unit == 'day':
        return now - timedelta(days=value)
    elif unit == 'week':
        return now - timedelta(weeks=value)
    elif unit == 'month':
        return now - timedelta(days=value * 30)
    elif unit == 'year':
        return now - timedelta(days=value * 365)
    return None


def detect_competitor_in_html(html):
    """Return the matched competitor keyword if found in the HTML, else None.

    This function normalizes the HTML (lowercase, non-alphanum -> spaces)
    and performs word-boundary regex matches to avoid false positives.
    """
    if not html:
        return None
    norm = re.sub(r"[^a-z0-9]", " ", html.lower())

    # First try exact keyword matches (normalized)
    for kw in COMPETITOR_KEYWORDS:
        kw_norm = re.sub(r"[^a-z0-9]", " ", kw.lower())
        if re.search(r"\b" + re.escape(kw_norm) + r"\b", norm):
            return kw

    # Fallback: check for compact tokens (e.g., 'prnewswire', 'businesswire', 'newsvoir')
    fallback_tokens = {
        "prnewswire": "PR Newswire",
        "businesswire": "Businesswire India",
        "ht": "HT Syndication",  # 'ht' alone is noisy; usually appears with 'syndication'
        "newsvoir": "Newsvoir",
        "pnn": "PNN",
        "asianet": "Asianet",
    }
    for token, out in fallback_tokens.items():
        if token in norm:
            # for 'ht' we try to ensure 'syndication' nearby
            if token == "ht":
                if "syndication" in norm:
                    return out
                continue
            return out

    return None


def scrape_pti_press_releases(date_limit=None):
    """Scrape PTI press releases with optional date filtering.
    
    Args:
        date_limit: String like '1week', '2month', '1year' or None for no limit
    """
    global BROWSER_CONTEXT
    cutoff_date = parse_date_limit(date_limit) if date_limit else None
    if cutoff_date:
        print(f"📅 Date filter active: only articles from {cutoff_date.date()} onwards")
    
    # Initialize database connection
    conn = db.get_connection()
    cursor = conn.cursor()
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 720},
        )
        context.set_extra_http_headers({
            "Accept-Language": "en-US,en;q=0.9",
            "DNT": "1",
        })
        BROWSER_CONTEXT = context  # Store for callback
        page = context.new_page()
        page.set_default_navigation_timeout(90000)
        page.set_default_timeout(30000)

        # A secondary page used to open individual articles and inspect their content
        article_page = context.new_page()

        page.goto(PRESS_RELEASES_URL, wait_until="domcontentloaded")
        page.wait_for_selector(ARTICLE_SELECTOR, timeout=20000)
        competitor = "press-releases"
        
        # Fetch already-seen URLs
        cursor.execute(
            "SELECT article_url FROM articles WHERE main_url = %s",
            (PRESS_RELEASES_URL,),
        )
        seen_urls = {row[0] for row in cursor.fetchall() or []}

        while True:
            print(f"\n🟦 Scraping page: {page.url}")

            links = page.locator(ARTICLE_SELECTOR)
            count = links.count()
            print(f"🟢 Articles found: {count}")

            old_articles_count = 0
            for i in range(count):
                href = links.nth(i).get_attribute("href")
                if not href:
                    continue
                if href.startswith("/"):
                    href = urljoin(BASE_URL, href)
                if href in seen_urls:
                    continue
                
                # Check date limit if specified (PTI URLs contain date: /press-releases/20251203)
                if cutoff_date:
                    date_match = re.search(r'/(\d{8})', href)
                    if date_match:
                        try:
                            article_date = datetime.strptime(date_match.group(1), '%Y%m%d')
                            if article_date < cutoff_date:
                                old_articles_count += 1
                                continue
                        except ValueError:
                            pass
                
                # Default competitor value for PTI press releases
                detected_competitor = "press-releases"

                # Try to fetch the individual article and inspect its HTML for keywords
                try:
                    # Wait for network to settle; disclaimer may be injected later.
                    article_page.goto(href, wait_until="networkidle", timeout=30000)
                    # small extra pause to allow any lazy-loaded disclaimer text
                    article_page.wait_for_timeout(400)
                    html = article_page.content()
                    detected = detect_competitor_in_html(html)
                    if detected:
                        detected_competitor = detected
                except Exception as e:
                    # If fetching the article fails, keep default competitor
                    print(f"   ↳ Warning: failed to inspect article for competitor ({href}): {e}")

                seen_urls.add(href)
                
                # Save to database
                cursor.execute(
                    """
                    INSERT INTO articles (publication_name, competitor, main_url, article_url)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (article_url) DO NOTHING
                    """,
                    ("PTI", detected_competitor, PRESS_RELEASES_URL, href),
                )
                conn.commit()
                
                if cursor.rowcount > 0:
                    print(f"✅ Saved Article URL: {href}")
                    
                    # Immediate parsing if enabled
                    if IMMEDIATE_PARSE and PARSE_CALLBACK:
                        cursor.execute("SELECT id FROM articles WHERE article_url = %s", (href,))
                        row = cursor.fetchone()
                        if row:
                            PARSE_CALLBACK(row[0], href, browser_context=BROWSER_CONTEXT)
            
            # Stop if date limit is active and most articles on this page are too old
            if cutoff_date and old_articles_count > 0:
                if old_articles_count >= count * 0.8:  # 80% or more are old
                    print(f"⏹️  Stopping: {old_articles_count}/{count} articles older than {cutoff_date.date()}")
                    break
                else:
                    print(f"ℹ️  Skipped {old_articles_count} old articles on this page")

            next_button = page.locator(NEXT_BUTTON_SELECTOR)
            if next_button.count() == 0:
                print("✅ No more pages. Done.")
                break

            next_classes = next_button.first.get_attribute("class") or ""
            if "disabled" in next_classes:
                print("✅ No more pages. Done.")
                break

            link = next_button.first.locator("a")
            if link.count() == 0:
                print("⚠ Next button present but no link to click; stopping.")
                break

            print("➡ Clicking Next page...")
            link.first.click()
            page.wait_for_load_state("domcontentloaded")
            page.wait_for_selector(ARTICLE_SELECTOR, timeout=20000)
            page.wait_for_timeout(600)

        # close pages and browser
        try:
            article_page.close()
        except Exception:
            pass
        BROWSER_CONTEXT = None
        cursor.close()
        conn.close()
        context.close()
        browser.close()

if __name__ == "__main__":
    date_limit = None
    if len(sys.argv) > 1:
        date_limit = sys.argv[1]
        print(f"Running PTI scraper with date limit: {date_limit}")
    scrape_pti_press_releases(date_limit=date_limit)

