from playwright.sync_api import sync_playwright
import sys
import json
from datetime import datetime, timedelta
from urllib.parse import urljoin
from config.db_config import db

BASE_URL = "https://www.aninews.in"

# Flag to enable immediate parsing (set by pipeline)
IMMEDIATE_PARSE = False
PARSE_CALLBACK = None
BROWSER_CONTEXT = None  # Shared browser context for parsing

TOPIC_URLS = [
    "https://www.aninews.in/topic/businesswire-india/",
    "https://www.aninews.in/topic/prnewswire/",
    "https://www.aninews.in/topic/newsvoir/",
    "https://www.aninews.in/topic/pnn/",
    "https://www.aninews.in/topic/smpl/",
    "https://www.aninews.in/topic/india-pr-distribution/",
    "https://www.aninews.in/topic/atk/",
    "https://www.aninews.in/topic/ht-syndication/",
    "https://www.aninews.in/topic/vmpl/"
]

SCROLL_SCRIPT = "window.scrollBy(0, window.innerHeight * 2)"
SCROLL_PAUSE_MS = 900
SCROLL_STABLE_THRESHOLD = 2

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

# ---------------- Scraper Functions ----------------
def scrape_topic(page, topic_url, date_limit=None):
    page.goto(topic_url, wait_until="domcontentloaded", timeout=90000)
    
    # Infer competitor name from URL
    competitor = topic_url.rstrip("/").split("/")[-1]

    conn = db.get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT article_url FROM articles WHERE main_url = %s",
        (topic_url,),
    )
    seen_urls = set(row[0] for row in cursor.fetchall())

    while True:
        print(f"\n🟦 Scraping page: {page.url}")

        # Scroll until no new cards load
        cards = page.locator("section.extra-news-block.section-gap div div div figure figcaption a h6")
        last_total = -1
        stable_runs = 0
        while stable_runs < SCROLL_STABLE_THRESHOLD:
            page.evaluate(SCROLL_SCRIPT)
            page.wait_for_timeout(SCROLL_PAUSE_MS)
            total_now = cards.count()
            if total_now == last_total:
                stable_runs += 1
            else:
                stable_runs = 0
                last_total = total_now

        # Get all articles
        total = cards.count()
        print(f"🟢 Articles found: {total}")

        old_articles_count = 0
        for i in range(total):
            title_el = cards.nth(i)
            url = title_el.locator("..").get_attribute("href")
            if not url:
                continue
            if url.startswith("/"):
                url = urljoin(BASE_URL, url)
            if url in seen_urls:
                continue
            
            # Check date limit if specified
            if date_limit:
                # Extract date from URL (ANI URLs contain date: /news/business/title20251203153339)
                import re
                date_match = re.search(r'(\d{8})', url)
                if date_match:
                    try:
                        article_date = datetime.strptime(date_match.group(1), '%Y%m%d')
                        if article_date < date_limit:
                            old_articles_count += 1
                            continue
                    except ValueError:
                        pass  # If date parsing fails, include the article
            
            seen_urls.add(url)
            
            # Save to database
            cursor.execute(
                """
                INSERT INTO articles (publication_name, competitor, main_url, article_url)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (article_url) DO NOTHING
                """,
                ("ANI", competitor, topic_url, url),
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
        
        # Stop if date limit is active and most articles on this page are too old
        if date_limit and old_articles_count > 0:
            if old_articles_count >= total * 0.8:  # 80% or more are old
                print(f"⏹️  Stopping: {old_articles_count}/{total} articles older than {date_limit.date()}")
                break
            else:
                print(f"ℹ️  Skipped {old_articles_count} old articles on this page")

        # Pagination: click Next
        next_btn = page.locator("li.page-elem-wrap.page-next > a")
        if next_btn.count() == 0:
            print("✅ No more pages. Done.")
            break

        print("➡ Clicking Next page...")
        next_btn.click()
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(1200)
    
    cursor.close()
    conn.close()


def scrape_all_topics(date_limit=None):
    """Scrape all ANI topics with optional date filtering.
    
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
        page.set_default_timeout(30000)

        for topic_url in TOPIC_URLS:
            print(f"\n===== Starting topic: {topic_url} =====")
            scrape_topic(page, topic_url, date_limit=cutoff_date)

        BROWSER_CONTEXT = None
        context.close()
        browser.close()

if __name__ == "__main__":
    date_limit = None
    if len(sys.argv) > 1:
        date_limit = sys.argv[1]
        print(f"Running ANI scraper with date limit: {date_limit}")
    scrape_all_topics(date_limit=date_limit)
