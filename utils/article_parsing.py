from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from newspaper import Article
from bs4 import BeautifulSoup
from dateutil import parser as dateparser
from config.db_config import db


class PlaywrightFetcher:
    """Reuse a single Playwright browser/page for faster fetches."""

    def __init__(self, headless=True, max_retries=2):
        self.max_retries = max_retries
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=headless)
        self.context = self.browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 720},
        )
        self.context.set_extra_http_headers({
            "Accept-Language": "en-US,en;q=0.9",
            "DNT": "1",
        })
        self.page = self.context.new_page()

    def close(self):
        try:
            if self.page:
                self.page.close()
        finally:
            try:
                self.context.close()
            finally:
                try:
                    self.browser.close()
                finally:
                    self.playwright.stop()

    def fetch(self, url):
        last_error = None
        for attempt in range(1, self.max_retries + 2):
            try:
                response = self.page.goto(url, wait_until="domcontentloaded", timeout=45000)
                try:
                    self.page.wait_for_selector("#newsheading, h1.title, h1.headline", timeout=15000)
                except PlaywrightTimeoutError:
                    print("   ↳ Primary headline selector not found before timeout; continuing with current DOM")
                html = self.page.content()
                status = response.status if response else None
                if status and status >= 400:
                    raise RuntimeError(f"HTTP status {status}")
                return html, status
            except PlaywrightTimeoutError as exc:
                last_error = exc
                print(f"   ↳ Playwright timeout on attempt {attempt}: {exc}")
            except Exception as exc:
                last_error = exc
                print(f"   ↳ Playwright navigation error on attempt {attempt}: {exc}")

            if attempt <= self.max_retries:
                print("   ↳ Retrying after short wait...")
                self.page.wait_for_timeout(2000)
            else:
                break

        if last_error:
            raise last_error
        raise RuntimeError("Playwright navigation failed without raising an explicit error")

def parse_date_string(value):
    if not value:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        return dateparser.parse(value)
    except (ValueError, TypeError, OverflowError):
        return None


PUBLISH_DATE_KEYS = {
    "datepublished",
    "article:published",
    "article:published_time",
    "og:published_time",
    "pubdate",
    "publish-date",
    "publish_date",
    "publication_date",
    "datecreated",
    "dc.date",
}


UPDATED_DATE_KEYS = {
    "datemodified",
    "article:modified",
    "article:modified_time",
    "og:updated_time",
    "updated",
    "updated_time",
    "lastmod",
    "last-modified",
    "last_modified",
    "modification_date",
}


def extract_dates_from_soup(soup):
    publish_candidates = []
    updated_candidates = []

    def collect_candidates(keys_set):
        items = []
        lowered = {key.lower() for key in keys_set}
        attrs_to_check = ["itemprop", "property", "name", "http-equiv", "id", "class"]
        for attr in attrs_to_check:
            for element in soup.find_all(attrs={attr: True}):
                raw_value = element.get(attr)
                values = raw_value if isinstance(raw_value, list) else [raw_value]
                match = False
                for value in values:
                    if isinstance(value, str) and value.lower() in lowered:
                        match = True
                        break
                if not match:
                    continue
                text = element.get("content") or element.get("datetime") or element.get_text(" ", strip=True)
                if text:
                    items.append(text)
        return items

    publish_candidates.extend(collect_candidates(PUBLISH_DATE_KEYS))
    updated_candidates.extend(collect_candidates(UPDATED_DATE_KEYS))

    # Include explicit Updated:/Published: text blocks
    for label in ["published:", "posted:"]:
        for node in soup.find_all(string=lambda s: isinstance(s, str) and label in s.lower()):
            text = node.strip()
            if text:
                publish_candidates.append(text.split(":" , 1)[-1].strip())

    for label in ["updated:", "last updated:"]:
        for node in soup.find_all(string=lambda s: isinstance(s, str) and label in s.lower()):
            text = node.strip()
            if text:
                updated_candidates.append(text.split(":" , 1)[-1].strip())

    def first_valid(candidates):
        seen = set()
        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            parsed = parse_date_string(candidate)
            if parsed:
                return parsed
        return None

    return first_valid(publish_candidates), first_valid(updated_candidates)


def parse_with_newspaper(url, html):
    """Use newspaper3k to parse the article; return None on failure."""
    article = Article(url)
    article.set_html(html)
    try:
        article.parse()
    except Exception as exc:  # newspaper can raise generic Exception
        print(f"   ↳ Newspaper parse failed: {exc}")
        return None
    return {
        "title": article.title,
        "publish_date": article.publish_date,
        "content": article.text,
        "updated_date": None,
    }


def parse_with_bs4(url, html, soup=None):
    """Fallback parser capable of handling IANS and ANI layouts."""
    if soup is None:
        soup = BeautifulSoup(html, "html.parser")

    title_tag = soup.select_one("#newsheading") or soup.select_one("h1.title") or soup.find("h1")
    title = title_tag.get_text(" ", strip=True) if title_tag else ""

    publish_date = None
    updated_date = None

    # IANS specific date block
    if "ians.in" in url:
        date_tag = soup.select_one(".ians-author-brand-detial ul li")
        if date_tag:
            date_text = date_tag.get_text(" ", strip=True)
            parsed = parse_date_string(date_text)
            if parsed:
                publish_date = parsed

    # ANI updated date resides under itemprop="dateModified"
    if "aninews.in" in url:
        updated_tag = soup.select_one("[itemprop='dateModified']")
        if updated_tag:
            updated_date = parse_date_string(updated_tag.get_text(" ", strip=True))

    if "ptinews.com" in url:
        date_tag = soup.select_one(".time-origin .r-time")
        if date_tag:
            date_text = date_tag.get_text(" ", strip=True)
            publish_part = date_text.split("|")[0].strip()
            parsed = parse_date_string(publish_part)
            if parsed:
                publish_date = parsed
        if updated_date is None:
            meta_updated_tag = soup.select_one("meta[property='article:modified_time']")
            if meta_updated_tag and meta_updated_tag.get("content"):
                updated_date = parse_date_string(meta_updated_tag["content"])

    meta_publish, meta_updated = extract_dates_from_soup(soup)
    if not publish_date and meta_publish:
        publish_date = meta_publish
    if not updated_date and meta_updated:
        updated_date = meta_updated

    body_selectors = [
        ".full-article-details",
        "[itemprop='articleBody']",
        ".article-body",
        ".article__body",
        ".article-content",
        ".news-content",
        "article",
    ]
    content = ""
    for selector in body_selectors:
        body_tag = soup.select_one(selector)
        if body_tag:
            paragraphs = []
            for tag in body_tag.find_all(["p", "div"]):
                text = tag.get_text(" ", strip=True)
                if text:
                    paragraphs.append(text)
            content = "\n\n".join(paragraphs)
            if content:
                break

    return {
        "title": title,
        "publish_date": publish_date,
        "updated_date": updated_date,
        "content": content,
    }

if __name__ == "__main__":
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("SELECT id, article_url FROM articles WHERE content IS NULL")
    rows = cursor.fetchall()

    if not rows:
        print("ℹ No pending articles found; content column already populated.")

    fetcher = None
    try:
        if rows:
            fetcher = PlaywrightFetcher()
        for row in rows:
            article_id, url = row
            print(f"📰 Processing: {url}")
            try:
                html, http_status = fetcher.fetch(url)
                print(f"   ↳ HTTP status: {http_status}")
                print(f"   ↳ HTML size: {len(html)} bytes")
                soup = BeautifulSoup(html, "html.parser")
                meta_publish_date, meta_updated_date = extract_dates_from_soup(soup)

                parsed_primary = parse_with_newspaper(url, html)
                parsed_bs4 = parse_with_bs4(url, html, soup=soup)

                if (not parsed_primary or
                        parsed_primary["title"].strip() in {"", "IANS"} or
                        not parsed_primary["content"].strip()):
                    print("   ↳ Newspaper parser returned incomplete data; using BeautifulSoup fallback")
                    parsed = parsed_bs4
                else:
                    parsed = parsed_primary
                    for field in ("title", "publish_date", "content", "updated_date"):
                        primary_value = parsed.get(field)
                        if field == "content":
                            needs_update = not primary_value or not str(primary_value).strip()
                        else:
                            needs_update = primary_value in (None, "")
                        if needs_update:
                            parsed[field] = parsed_bs4.get(field)

                title = (parsed.get("title") or "").strip()
                publish_date = parsed.get("publish_date")
                updated_date = parsed.get("updated_date")
                if not publish_date and meta_publish_date:
                    publish_date = meta_publish_date
                if not updated_date and meta_updated_date:
                    updated_date = meta_updated_date
                if not publish_date and updated_date:
                    publish_date = updated_date
                    print("ℹ Publish date missing; using updated date instead")
                content = parsed.get("content", "").strip()

                if not title:
                    print("⚠ Content parser produced an empty title")
                if not content.strip():
                    preview = html[:200].replace("\n", " ")
                    print("⚠ Extracted content is empty; HTML preview:")
                    print(f"   {preview}...")
                if publish_date is None:
                    print("ℹ Publish date missing from page metadata")

                if not title or not content:
                    raise ValueError("Parsed article missing required fields; skipping update")

                cursor.execute("""
                    UPDATE articles
                    SET title=?, publish_date=?, content=?
                    WHERE id=?
                """, (title, publish_date.isoformat() if hasattr(publish_date, "isoformat") else publish_date, content, article_id))
                conn.commit()
                print(f"✅ Saved: {title} ({publish_date})")

            except Exception as e:
                print(f"⚠ Failed: {e}")
    finally:
        if fetcher:
            fetcher.close()

    conn.close()
