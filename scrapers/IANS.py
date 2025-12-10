from playwright.sync_api import sync_playwright
import sys
import time
import json
from datetime import datetime, timedelta
from urllib.parse import urljoin
from config.db_config import db

# Flag to enable immediate parsing (set by pipeline)
IMMEDIATE_PARSE = False
PARSE_CALLBACK = None
BROWSER_CONTEXT = None  # Shared browser context for parsing

# ---------------- Config ----------------
BASE_URL = "https://ians.in"
TOPIC_URLS = [
    "https://ians.in/business-wire",
    "https://ians.in/pr-news-wire",
    "https://ians.in/vmpl-news"
]
SCROLL_PAUSE_SECONDS = 1.5
SCROLL_SCRIPT = "window.scrollBy(0, window.innerHeight * 2)"

# ---------------- Date Filtering ----------------
def parse_date_limit(date_limit_str):
    """Parse date limit string like '1day', '1week', '2month', '1year' and return cutoff datetime."""
    if not date_limit_str:
        return None
    
    import re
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

# ---------------- Scraper ----------------
def scrape_ians_topic(page, topic_url, date_limit=None):
    page.goto(topic_url, wait_until="networkidle", timeout=90000)
    competitor = topic_url.rstrip("/").split("/")[-1]

    print(f"\n🟦 Starting scrape for: {topic_url}")

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT article_url FROM articles WHERE main_url = %s", (topic_url,)
    )
    seen_urls = set(row[0] for row in cursor.fetchall())
    
    last_height = 0
    processed_count = 0
    consecutive_old_batches = 0

    while True:
        # Scroll down to load more articles
        page.evaluate(SCROLL_SCRIPT)
        page.wait_for_timeout(int(SCROLL_PAUSE_SECONDS * 1000))

        # Article links
        cards = page.locator("#blog article div.entry-hed h2 a")
        total = cards.count()
        print(f"🟢 Articles found so far: {total}")

        # Insert into SQLite
        if total > processed_count:
            batch_old_count = 0
            batch_new_count = 0
            for i in range(processed_count, total):
                url = cards.nth(i).get_attribute("href")
                if not url:
                    continue
                url = url.strip()

                # Normalize & validate URL: accept absolute (http/https) or root-relative (/...)
                if url.startswith("/"):
                    url = urljoin(BASE_URL, url)
                elif url.startswith("http://") or url.startswith("https://"):
                    pass
                else:
                    # Skip invalid or malformed hrefs like 'ht', javascript:, mailto:, etc.
                    print(f"   ↳ Skipping invalid/non-URL href: {url!r}")
                    continue

                if url in seen_urls:
                    continue
                
                # Check date limit if specified (IANS URLs may contain date in path)
                if date_limit:
                    import re
                    date_match = re.search(r'/(\d{4})/(\d{2})/(\d{2})/', url)
                    if date_match:
                        try:
                            article_date = datetime(int(date_match.group(1)), int(date_match.group(2)), int(date_match.group(3)))
                            if article_date < date_limit:
                                batch_old_count += 1
                                continue
                        except ValueError:
                            pass
                
                seen_urls.add(url)
                batch_new_count += 1
                
                # Save to database
                cursor.execute(
                    """
                    INSERT INTO articles (publication_name, competitor, main_url, article_url)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (article_url) DO NOTHING
                    """,
                    ("IANS", competitor, topic_url, url),
                )
                conn.commit()
                
                if cursor.rowcount > 0:
                    print(f"✅ Saved Article URL: {url}")
                    
                    # Immediate parsing if enabled
                    if IMMEDIATE_PARSE and PARSE_CALLBACK:
                        cursor.execute("SELECT id FROM articles WHERE article_url = %s", (url,))
                        row = cursor.fetchone()
                        if row:
                            PARSE_CALLBACK(row[0], url, browser_context=BROWSER_CONTEXT)
            # Track consecutive batches with mostly old articles
            if date_limit and batch_old_count > 0:
                if batch_new_count == 0:
                    consecutive_old_batches += 1
                    print(f"ℹ️  Batch had {batch_old_count} old articles, no new ones (streak: {consecutive_old_batches})")
                    if consecutive_old_batches >= 3:
                        print(f"⏹️  Stopping: 3 consecutive batches with only old articles")
                        break
                else:
                    consecutive_old_batches = 0
                    print(f"ℹ️  Skipped {batch_old_count} old articles in this batch")

            processed_count = total

        # Stop when no new content is loaded
        new_height = page.evaluate("document.body.scrollHeight")
        if new_height == last_height:
            print("✅ No more articles to load. Done.")
            break
        last_height = new_height
    
    cursor.close()
    conn.close()

def scrape_all_ians_topics(date_limit=None):
    """Scrape all IANS topics with optional date filtering.
    
    Args:
        date_limit: String like '1week', '2month', '1year' or None for no limit
    """
    global BROWSER_CONTEXT
    cutoff_date = parse_date_limit(date_limit) if date_limit else None
    if cutoff_date:
        print(f"📅 Date filter active: only articles from {cutoff_date.date()} onwards")
    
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

        for topic_url in TOPIC_URLS:
            scrape_ians_topic(page, topic_url, date_limit=cutoff_date)

        BROWSER_CONTEXT = None
        context.close()
        browser.close()

if __name__ == "__main__":
    date_limit = None
    if len(sys.argv) > 1:
        date_limit = sys.argv[1]
        print(f"Running IANS scraper with date limit: {date_limit}")
    scrape_all_ians_topics(date_limit=date_limit)
