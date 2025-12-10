"""
News Scraping Pipeline
Runs ANI, PTI, and IANS scrapers sequentially, then extracts article content.
"""

import json
import os
import sys
from datetime import datetime
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from config.logger_config import pipeline_logger, log_api_error, log_api_success
from config.db_config import db, setup_database

# Set Mistral API key if not already set
if not os.getenv("MISTRAL_API_KEY"):
    # Default API key from abc.py
    os.environ["MISTRAL_API_KEY"] = "kZGz040ZqjpIrTTP4zOJgFgKMTdGPRYy"
    pipeline_logger.info("MISTRAL_API_KEY auto-configured")

# Import the scraper modules
import scrapers.ANI as ANI
import scrapers.PTI as PTI
import scrapers.IANS as IANS
import utils.article_parsing as article_parsing

try:
    from utils.ai_analysis import CompanyNameAnalyzer, AnalyzerUnavailable
except ImportError:
    CompanyNameAnalyzer = None  # type: ignore[assignment]
    AnalyzerUnavailable = None  # type: ignore[assignment]

# Import Agent for company research
try:
    from agents.Agent import company_intel_agent
    AGENT_AVAILABLE = True
except ImportError:
    company_intel_agent = None
    AGENT_AVAILABLE = False
    pipeline_logger.warning("Agent module not available")

# Thread-safe database lock
db_lock = Lock()


def setup_unified_database():
    """
    Create PostgreSQL database with all required columns.
    Ensures the database schema is ready for all scrapers.
    """
    setup_database()
    print("✅ PostgreSQL database setup complete")


def run_scraper(name, scraper_func):
    """
    Run a single scraper with error handling and timing.
    
    Args:
        name: Name of the scraper (e.g., "ANI")
        scraper_func: Function to call for scraping
    """
    print(f"\n{'='*60}")
    print(f"🚀 Starting {name} scraper")
    print(f"{'='*60}")
    start_time = datetime.now()
    
    try:
        scraper_func()
        duration = (datetime.now() - start_time).total_seconds()
        print(f"✅ {name} scraper completed in {duration:.2f} seconds")
        return True
    except Exception as e:
        duration = (datetime.now() - start_time).total_seconds()
        print(f"❌ {name} scraper failed after {duration:.2f} seconds")
        print(f"Error: {str(e)}")
        traceback.print_exc()
        return False


def get_article_stats():
    """Get statistics about articles in the database."""
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # Total articles
    cursor.execute("SELECT COUNT(*) FROM articles")
    total = cursor.fetchone()[0]
    
    # Articles by publication
    cursor.execute("""
        SELECT publication_name, COUNT(*) 
        FROM articles 
        GROUP BY publication_name
    """)
    by_publication = dict(cursor.fetchall())
    
    # Articles with content
    cursor.execute("SELECT COUNT(*) FROM articles WHERE content IS NOT NULL AND content != ''")
    with_content = cursor.fetchone()[0]
    
    # Articles without content
    cursor.execute("SELECT COUNT(*) FROM articles WHERE content IS NULL OR content = ''")
    without_content = cursor.fetchone()[0]
    
    cursor.close()
    conn.close()
    
    return {
        'total': total,
        'by_publication': by_publication,
        'with_content': with_content,
        'without_content': without_content
    }


def run_pipeline(skip_scraping=False, skip_parsing=False, date_limit=None, workers=3):
    """
    Run the complete pipeline:
    1. Setup database
    2. Run ANI scraper
    3. Run PTI scraper
    4. Run IANS scraper
    5. Migrate IANS data
    6. Extract article content (parallel)
    
    Args:
        skip_scraping: If True, skip the scraping phase
        skip_parsing: If True, skip the parsing phase
        date_limit: Optional date limit string like '1week', '2month', '1year'
        workers: Number of parallel workers for article parsing (default: 3)
    """
    pipeline_start = datetime.now()
    pipeline_logger.info("="*60)
    pipeline_logger.info("NEWS SCRAPING PIPELINE STARTED")
    pipeline_logger.info("="*60)
    pipeline_logger.info(f"Start time: {pipeline_start.strftime('%Y-%m-%d %H:%M:%S')}")
    pipeline_logger.info(f"Config: skip_scraping={skip_scraping}, skip_parsing={skip_parsing}, date_limit={date_limit}, workers={workers}")
    
    print("\n" + "="*60)
    print("🔄 NEWS SCRAPING PIPELINE STARTED")
    print("="*60)
    print(f"Start time: {pipeline_start.strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Step 1: Setup database
    print("\n📊 Step 1: Setting up database...")
    setup_unified_database()
    
    # Show initial stats
    print("\n📈 Initial database statistics:")
    stats = get_article_stats()
    print(f"   Total articles: {stats['total']}")
    for pub, count in stats['by_publication'].items():
        print(f"   - {pub}: {count}")
    
    # Step 2-4: Run scrapers with immediate parsing
    if not skip_scraping:
        if date_limit:
            print(f"📅 Scraping with date limit: {date_limit}")
        
        print("\n🔄 IMMEDIATE PARSE MODE: Scrape → Parse → Analyze → Store (one by one)")
        
        # Setup AI analyzer
        analyzer = None
        if CompanyNameAnalyzer is not None:
            try:
                analyzer = CompanyNameAnalyzer()
                print("🤖 AI company extraction enabled")
                pipeline_logger.info("AI company extraction enabled")
                
                # Check if agent is available
                if AGENT_AVAILABLE and company_intel_agent:
                    print("🤖 Agent research enabled - will run after company extraction")
                    pipeline_logger.info("Agent research enabled")
                else:
                    print("ℹ️  Agent research disabled - module not available")
                    pipeline_logger.info("Agent research disabled")
                    
            except Exception as exc:
                analyzer = None
                print(f"⚠️ AI analysis unavailable: {exc}")
                pipeline_logger.error(f"AI analysis unavailable: {exc}")
                import traceback
                traceback.print_exc()
                log_api_error(pipeline_logger, "AI Analyzer", exc)
        else:
            print("ℹ AI analysis module not available")
            pipeline_logger.warning("AI analysis module not available")
        
        # Create parse callback that processes articles immediately
        def immediate_parse_callback(article_id, url, browser_context=None):
            print(f"  ⚡ Parsing: {url}")
            
            # Use provided context or create new one
            if browser_context:
                parse_page = browser_context.new_page()
            else:
                fetcher = article_parsing.PlaywrightFetcher()
            
            try:
                if browser_context:
                    response = parse_page.goto(url, wait_until="domcontentloaded", timeout=45000)
                    try:
                        parse_page.wait_for_selector("#newsheading, h1.title, h1.headline", timeout=15000)
                    except Exception:
                        pass
                    html = parse_page.content()
                    http_status = response.status if response else None
                else:
                    html, http_status = fetcher.fetch(url)
                
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(html, "html.parser")
                meta_publish_date, meta_updated_date = article_parsing.extract_dates_from_soup(soup)
                
                parsed_primary = article_parsing.parse_with_newspaper(url, html)
                parsed_bs4 = article_parsing.parse_with_bs4(url, html, soup=soup)
                
                if (not parsed_primary or
                        parsed_primary["title"].strip() in {"", "IANS"} or
                        not parsed_primary["content"].strip()):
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
                
                content = parsed.get("content", "").strip()
                
                # Debug: Show date extraction status
                date_str = ""
                if publish_date:
                    date_display = publish_date.isoformat() if hasattr(publish_date, "isoformat") else str(publish_date)
                    date_str = f" | Date: {date_display[:10]}"
                else:
                    date_str = " | ⚠️ No date"
                
                companies_payload = None
                companies_str = ""
                agent_research_data = None
                
                if analyzer and content:
                    try:
                        companies = analyzer.extract_companies(content)
                        companies_payload = json.dumps(companies)
                        if companies:
                            companies_str = f" | Companies: {', '.join(companies[:3])}"
                            
                            # Run agent research for the first company
                            if AGENT_AVAILABLE and company_intel_agent and companies:
                                try:
                                    print(f"  🤖 Running agent research for: {companies[0]}")
                                    pipeline_logger.info(f"Agent research started for: {companies[0]}")
                                    
                                    # Import the get_company_data_json function from Agent.py
                                    try:
                                        from agents.Agent import get_company_research
                                        
                                        # Get company data - this handles all API calls and JSON generation
                                        agent_research_data = get_company_research(companies[0])
                                        
                                        if agent_research_data:
                                            print(f"  ✅ Agent research completed for {companies[0]}")
                                            print(f"  📋 Agent response keys: {list(agent_research_data.keys())}")
                                        else:
                                            print(f"  ⚠️ Agent returned empty data")
                                            agent_research_data = {}
                                    
                                    except Exception as agent_prep_error:
                                        print(f"  ⚠️ Agent preparation failed: {agent_prep_error}")
                                        agent_research_data = {}
                                
                                except Exception as agent_error:
                                    print(f"  ⚠️ Agent research failed: {agent_error}")
                                    pipeline_logger.error(f"Agent research failed for {companies[0]}: {agent_error}")
                                    log_api_error(pipeline_logger, "Agent Research", agent_error, url=url, article_id=article_id)
                                    agent_research_data = {}
                            
                    except Exception as ai_error:
                        print(f"  ⚠️ AI extraction failed: {ai_error}")
                        log_api_error(pipeline_logger, "Mistral AI", ai_error, url=url, article_id=article_id)
                elif not analyzer:
                    companies_str = " | (AI disabled)"
                
                if title and content:
                    # Convert publish_date to string
                    publish_date_str = None
                    if publish_date:
                        if hasattr(publish_date, "isoformat"):
                            publish_date_str = publish_date.isoformat()
                        else:
                            publish_date_str = str(publish_date)
                    
                    # Extract flat fields from agent research data
                    company_name = None
                    company_website = None
                    communicator_name = None
                    communicator_designation = None
                    communicator_contact = None
                    communicator_email = None
                    communicator_linkedin = None
                    communicator_location = None
                    marketing_name = None
                    marketing_designation = None
                    marketing_contact = None
                    marketing_email = None
                    marketing_linkedin = None
                    marketing_location = None
                    founder_name = None
                    founder_designation = None
                    founder_contact = None
                    founder_email = None
                    founder_linkedin = None
                    other_contacts_json = None
                    
                    # Initialize organization fields
                    org_industry = None
                    org_employee_headcount = None
                    org_annual_revenue = None
                    org_annual_revenue_printed = None
                    org_total_funding = None
                    org_founded_year = None
                    org_street_address = None
                    org_city = None
                    org_state = None
                    org_postal_code = None
                    org_country = None
                    org_location = None
                    org_description = None
                    org_linkedin_url = None
                    org_phone = None
                    
                    # Define cleanup function
                    def clean_value(val):
                        if val == "Not Available" or not val:
                            return None
                        return val
                    
                    if agent_research_data:
                        # Extract flat fields for separate columns
                        # The agent returns a flat JSON structure with all fields at root level
                        company_name = clean_value(agent_research_data.get("company_name"))
                        company_website = clean_value(agent_research_data.get("company_website") or agent_research_data.get("website"))
                        
                        # Check if we actually got any meaningful data from the agent
                        has_agent_data = any([
                            company_name,
                            agent_research_data.get("communicator_name"),
                            agent_research_data.get("marketing_name"),
                            agent_research_data.get("founder_name"),
                            agent_research_data.get("org_industry"),
                            agent_research_data.get("org_city")
                        ])
                        
                        if not has_agent_data:
                            print(f"  ⚠️ Agent returned empty/no data for '{companies[0]}' - likely not a business entity")
                            agent_research_data = {}
                        
                        print(f"\n📋 ========== AGENT DATA DEBUG ==========")
                        print(f"  Company Name (raw): {agent_research_data.get('company_name')}")
                        print(f"  Company Name (clean): {company_name}")
                        print(f"  Company Website (raw): {agent_research_data.get('company_website') or agent_research_data.get('website')}")
                        print(f"  Company Website (clean): {company_website}")
                        
                        # Extract Communicator (Direct from flat structure)
                        communicator_name = clean_value(agent_research_data.get("communicator_name"))
                        communicator_designation = clean_value(agent_research_data.get("communicator_designation"))
                        communicator_contact = clean_value(agent_research_data.get("communicator_contact"))
                        communicator_email = clean_value(agent_research_data.get("communicator_email"))
                        communicator_linkedin = clean_value(agent_research_data.get("communicator_linkedin"))
                        communicator_location = clean_value(agent_research_data.get("communicator_location"))
                        
                        print(f"\n  Corporate Communicator:")
                        print(f"  - Name: {communicator_name}")
                        print(f"  - Designation: {communicator_designation}")
                        print(f"  - Contact: {communicator_contact}")
                        print(f"  - Email: {communicator_email}")
                        print(f"  - LinkedIn: {communicator_linkedin}")
                        
                        # Extract Marketing Team (Direct from flat structure)
                        marketing_name = clean_value(agent_research_data.get("marketing_name"))
                        marketing_designation = clean_value(agent_research_data.get("marketing_designation"))
                        marketing_contact = clean_value(agent_research_data.get("marketing_contact"))
                        marketing_email = clean_value(agent_research_data.get("marketing_email"))
                        marketing_linkedin = clean_value(agent_research_data.get("marketing_linkedin"))
                        marketing_location = clean_value(agent_research_data.get("marketing_location"))
                        
                        print(f"\n  Marketing Team:")
                        print(f"  - Name: {marketing_name}")
                        print(f"  - Designation: {marketing_designation}")
                        print(f"  - Contact: {marketing_contact}")
                        print(f"  - Email: {marketing_email}")
                        print(f"  - LinkedIn: {marketing_linkedin}")
                        
                        # Extract Founders (Direct from flat structure)
                        founder_name = clean_value(agent_research_data.get("founder_name"))
                        founder_designation = clean_value(agent_research_data.get("founder_designation"))
                        founder_contact = clean_value(agent_research_data.get("founder_contact"))
                        founder_email = clean_value(agent_research_data.get("founder_email"))
                        founder_linkedin = clean_value(agent_research_data.get("founder_linkedin"))
                        
                        print(f"\n  Founders:")
                        print(f"  - Name: {founder_name}")
                        print(f"  - Designation: {founder_designation}")
                        print(f"  - Contact: {founder_contact}")
                        print(f"  - Email: {founder_email}")
                        print(f"  - LinkedIn: {founder_linkedin}")
                        
                        # Other Contacts (all team members) - store as JSON for JSONB column
                        other_contacts_list = agent_research_data.get("other_contacts", [])
                        if other_contacts_list:
                            other_contacts_json = json.dumps(other_contacts_list)
                        
                        # Organization Details - handle both nested and flat structures
                        org_details = agent_research_data.get("organization_details", {})
                        # If no nested org_details, try extracting from root level
                        if not org_details or isinstance(org_details, str):
                            org_details = {}
                        
                        print(f"\n  Organization Details:")
                        
                        # Extract org fields from flat structure or nested
                        org_industry = clean_value(org_details.get("industry") or agent_research_data.get("org_industry") or agent_research_data.get("industry"))
                        org_employee_headcount = clean_value(org_details.get("employee_headcount") or agent_research_data.get("org_employee_headcount") or agent_research_data.get("employee_headcount"))
                        
                        print(f"  - Industry: {org_industry}")
                        print(f"  - Employee Headcount: {org_employee_headcount}")
                        
                        # Convert "Not Available" to None for numeric BIGINT column
                        org_annual_revenue_val = org_details.get("annual_revenue_inr") or agent_research_data.get("org_annual_revenue")
                        org_annual_revenue = None
                        if org_annual_revenue_val and org_annual_revenue_val != "Not Available":
                            try:
                                org_annual_revenue = int(float(org_annual_revenue_val)) if isinstance(org_annual_revenue_val, (int, float, str)) else None
                            except (ValueError, TypeError):
                                org_annual_revenue = None
                        
                        org_annual_revenue_printed = org_details.get("annual_revenue_printed") or agent_research_data.get("org_annual_revenue_printed") or agent_research_data.get("annual_revenue")
                        org_total_funding = org_details.get("total_funding") or agent_research_data.get("org_total_funding") or agent_research_data.get("total_funding")
                        
                        org_annual_revenue_printed = clean_value(org_annual_revenue_printed)
                        org_total_funding = clean_value(org_total_funding)
                        
                        # Convert "Not Available" to None for numeric INTEGER column
                        org_founded_year_raw = org_details.get("founded_year") or agent_research_data.get("org_founded_year") or agent_research_data.get("founded_year")
                        org_founded_year = None
                        if org_founded_year_raw and org_founded_year_raw != "Not Available":
                            try:
                                org_founded_year = int(org_founded_year_raw) if isinstance(org_founded_year_raw, (int, str)) else None
                            except (ValueError, TypeError):
                                org_founded_year = None
                        
                        org_street_address = org_details.get("address") or org_details.get("street_address") or agent_research_data.get("org_street_address") or agent_research_data.get("address")
                        org_city = org_details.get("city") or agent_research_data.get("org_city")
                        org_state = org_details.get("state") or agent_research_data.get("org_state")
                        org_postal_code = org_details.get("postal_code") or agent_research_data.get("org_postal_code")
                        org_country = org_details.get("country") or agent_research_data.get("org_country")
                        org_location = org_details.get("location") or agent_research_data.get("org_location")
                        org_description = org_details.get("description") or agent_research_data.get("org_description")
                        org_linkedin_url = org_details.get("linkedin_url") or org_details.get("linkedin") or agent_research_data.get("org_linkedin_url") or agent_research_data.get("linkedin_url")
                        org_phone = org_details.get("phone") or agent_research_data.get("org_phone")
                        
                        # Clean up all string fields
                        org_street_address = clean_value(org_street_address)
                        org_city = clean_value(org_city)
                        org_state = clean_value(org_state)
                        org_postal_code = clean_value(org_postal_code)
                        org_country = clean_value(org_country)
                        org_location = clean_value(org_location)
                        org_description = clean_value(org_description)
                        org_linkedin_url = clean_value(org_linkedin_url)
                        org_phone = clean_value(org_phone)
                        
                        print(f"\n  Address: {org_street_address}, {org_city}, {org_state}, {org_postal_code}, {org_country}")
                        print(f"  LinkedIn: {org_linkedin_url}")
                        print(f"  Phone: {org_phone}")
                        print(f"  Founded Year: {org_founded_year}")
                        print(f"  Annual Revenue: {org_annual_revenue}")
                        print(f"📋 ========== END AGENT DATA DEBUG ==========\n")
                    
                    conn = db.get_connection()
                    cursor = conn.cursor()
                    
                    # Debug: Log what's about to be inserted
                    print(f"💾 ========== DATABASE INSERT DEBUG ==========")
                    print(f"  Company Name: {company_name}")
                    print(f"  Company Website: {company_website}")
                    print(f"  Communicator: {communicator_name} ({communicator_designation})")
                    print(f"  Communicator Email: {communicator_email}")
                    print(f"  Founder Name: {founder_name}")
                    print(f"  Org Industry: {org_industry}")
                    print(f"  Org City: {org_city}")
                    print(f"  Org Country: {org_country}")
                    print(f"  Org Founded Year: {org_founded_year}")
                    print(f"  Org Annual Revenue: {org_annual_revenue}")
                    print(f"💾 ========== END DATABASE DEBUG ==========\n")
                    
                    cursor.execute(
                        """
                        UPDATE articles
                        SET title=%s, publish_date=%s, content=%s, 
                            company_name=%s, company_website=%s,
                            communicator_name=%s, communicator_designation=%s, 
                            communicator_contact=%s, communicator_email=%s, 
                            communicator_linkedin=%s, communicator_location=%s,
                            marketing_name=%s, marketing_designation=%s,
                            marketing_contact=%s, marketing_email=%s,
                            marketing_linkedin=%s, marketing_location=%s,
                            founder_name=%s, founder_designation=%s,
                            founder_contact=%s, founder_email=%s,
                            founder_linkedin=%s,
                            other_contacts=%s,
                            org_industry=%s, org_employee_headcount=%s,
                            org_annual_revenue=%s, org_annual_revenue_printed=%s,
                            org_total_funding=%s, org_founded_year=%s,
                            org_street_address=%s, org_city=%s, org_state=%s,
                            org_postal_code=%s, org_country=%s,
                            org_location=%s, org_description=%s,
                            org_linkedin_url=%s, org_phone=%s
                        WHERE id=%s
                        """,
                        (
                            title,
                            publish_date_str,
                            content,
                            company_name,
                            company_website,
                            communicator_name,
                            communicator_designation,
                            communicator_contact,
                            communicator_email,
                            communicator_linkedin,
                            communicator_location,
                            marketing_name,
                            marketing_designation,
                            marketing_contact,
                            marketing_email,
                            marketing_linkedin,
                            marketing_location,
                            founder_name,
                            founder_designation,
                            founder_contact,
                            founder_email,
                            founder_linkedin,
                            other_contacts_json,
                            org_industry,
                            org_employee_headcount,
                            org_annual_revenue,
                            org_annual_revenue_printed,
                            org_total_funding,
                            org_founded_year,
                            org_street_address,
                            org_city,
                            org_state,
                            org_postal_code,
                            org_country,
                            org_location,
                            org_description,
                            org_linkedin_url,
                            org_phone,
                            article_id,
                        ),
                    )
                    conn.commit()
                    cursor.close()
                    conn.close()
                    print(f"  ✅ Stored: {title[:45]}...{date_str}{companies_str}")
                else:
                    print(f"  ⚠ Skipped: missing title or content")
            except Exception as e:
                print(f"  ❌ Parse failed: {e}")
                pipeline_logger.error(f"Parse failed for {url}: {e}")
                log_api_error(pipeline_logger, "Article Parser", e, url=url, article_id=article_id)
            finally:
                if browser_context:
                    try:
                        parse_page.close()
                    except Exception:
                        pass
                else:
                    fetcher.close()
        
        # Enable immediate parsing in all scrapers
        ANI.IMMEDIATE_PARSE = True
        ANI.PARSE_CALLBACK = immediate_parse_callback
        PTI.IMMEDIATE_PARSE = True
        PTI.PARSE_CALLBACK = immediate_parse_callback
        IANS.IMMEDIATE_PARSE = True
        IANS.PARSE_CALLBACK = immediate_parse_callback
        
        scrapers = [
            ("ANI", lambda: ANI.scrape_all_topics(date_limit=date_limit)),
            ("PTI", lambda: PTI.scrape_pti_press_releases(date_limit=date_limit)),
            ("IANS", lambda: IANS.scrape_all_ians_topics(date_limit=date_limit))
        ]
        
        success_count = 0
        for name, func in scrapers:
            if run_scraper(name, func):
                success_count += 1
        
        # Cleanup
        if analyzer:
            try:
                analyzer.close()
            except Exception:
                pass
        
        print(f"\n📊 Scraping summary: {success_count}/{len(scrapers)} scrapers completed successfully")
        
        # Show stats after scraping
        print("\n📈 Database statistics after scraping:")
        stats = get_article_stats()
        print(f"   Total articles: {stats['total']}")
        for pub, count in stats['by_publication'].items():
            print(f"   - {pub}: {count}")
        print(f"   Articles with content: {stats['with_content']}")
        print(f"   Articles pending parsing: {stats['without_content']}")
    else:
        print("\n⏭️  Skipping scraping phase")
    
    # Step 6: Extract article content (only if scraping was skipped)
    if not skip_parsing and skip_scraping:
        print("\n" + "="*60)
        print("🔍 Step 6: Extracting article content (PARALLEL)")
        print("="*60)
        print(f"⚡ Using {workers} parallel workers")
        
        analyzer = None
        conn = None
        try:
            if CompanyNameAnalyzer is not None:
                try:
                    analyzer = CompanyNameAnalyzer()
                    print("🤖 AI company extraction enabled")
                except Exception as exc:
                    analyzer = None
                    print(f"ℹ AI analysis unavailable: {exc}")
            else:
                print("ℹ AI analysis module not available; skipping company extraction")

            conn = db.get_connection()
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) FROM articles WHERE content IS NULL OR content = ''")
            pending_total = cursor.fetchone()[0]
            
            if not pending_total:
                print("✅ No pending articles found; all articles already have content.")
                cursor.close()
                conn.close()
                conn = None  # Mark as closed
            else:
                print(f"📝 Found {pending_total} articles to process in parallel")
                
                def process_article(article_data):
                    """Process a single article: fetch, parse, analyze, store."""
                    article_id, url = article_data
                    
                    # Each worker gets its own fetcher
                    worker_fetcher = article_parsing.PlaywrightFetcher()
                    try:
                        html, http_status = worker_fetcher.fetch(url)
                        
                        from bs4 import BeautifulSoup
                        soup = BeautifulSoup(html, "html.parser")
                        meta_publish_date, meta_updated_date = article_parsing.extract_dates_from_soup(soup)
                        
                        parsed_primary = article_parsing.parse_with_newspaper(url, html)
                        parsed_bs4 = article_parsing.parse_with_bs4(url, html, soup=soup)
                        
                        if (not parsed_primary or
                                parsed_primary["title"].strip() in {"", "IANS"} or
                                not parsed_primary["content"].strip()):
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
                        
                        content = parsed.get("content", "").strip()
                        
                        companies_payload = None
                        if analyzer:
                            try:
                                companies = analyzer.extract_companies(content)
                                companies_payload = json.dumps(companies)
                                if companies:
                                    return {
                                        "success": True,
                                        "article_id": article_id,
                                        "url": url,
                                        "title": title,
                                        "publish_date": publish_date,
                                        "content": content,
                                        "companies": companies,
                                        "companies_payload": companies_payload,
                                        "http_status": http_status
                                    }
                            except Exception as ai_error:
                                companies_payload = None
                        
                        if not title or not content:
                            return {
                                "success": False,
                                "article_id": article_id,
                                "url": url,
                                "error": "Missing required fields"
                            }
                        
                        return {
                            "success": True,
                            "article_id": article_id,
                            "url": url,
                            "title": title,
                            "publish_date": publish_date,
                            "content": content,
                            "companies": [],
                            "companies_payload": companies_payload,
                            "http_status": http_status
                        }
                    
                    except Exception as e:
                        return {
                            "success": False,
                            "article_id": article_id,
                            "url": url,
                            "error": str(e)
                        }
                    finally:
                        worker_fetcher.close()
                
                # Fetch all pending articles
                cursor.execute("SELECT id, article_url FROM articles WHERE content IS NULL OR content = ''")
                articles_to_process = cursor.fetchall()
                cursor.close()
                conn.close()
                conn = None  # Mark as closed
                
                processed = 0
                success_count = 0
                
                # Process articles in parallel using ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=workers) as executor:
                    # Submit all tasks
                    future_to_article = {
                        executor.submit(process_article, article): article 
                        for article in articles_to_process
                    }
                    
                    # Process results as they complete
                    for future in as_completed(future_to_article):
                        processed += 1
                        article_id, url = future_to_article[future]
                        
                        try:
                            result = future.result()
                            
                            if result["success"]:
                                # Thread-safe database write - create new connection per write
                                with db_lock:
                                    write_conn = db.get_connection()
                                    write_cursor = write_conn.cursor()
                                    write_cursor.execute(
                                        """
                                        UPDATE articles
                                        SET title=%s, publish_date=%s, content=%s
                                        WHERE id=%s
                                        """,
                                        (
                                            result["title"],
                                            result["publish_date"].isoformat() if hasattr(result["publish_date"], "isoformat") else result["publish_date"],
                                            result["content"],
                                            result["article_id"],
                                        ),
                                    )
                                    write_conn.commit()
                                    write_cursor.close()
                                    write_conn.close()
                                
                                success_count += 1
                                companies_str = f" | Companies: {', '.join(result['companies'])}" if result.get('companies') else ""
                                print(f"[{processed}/{pending_total}] ✅ {result['title'][:50]}...{companies_str}")
                            else:
                                print(f"[{processed}/{pending_total}] ⚠ Failed: {result['url']} - {result.get('error', 'Unknown error')}")
                        
                        except Exception as e:
                            print(f"[{processed}/{pending_total}] ❌ Exception processing {url}: {e}")
                
                print(f"\n📊 Processing complete: {success_count}/{pending_total} articles saved successfully")
            
            print("\n✅ Article parsing completed")
            
        except Exception as e:
            print(f"❌ Article parsing failed: {str(e)}")
            traceback.print_exc()
        finally:
            if analyzer:
                try:
                    analyzer.close()
                except Exception:
                    pass
            if conn:
                conn.close()
    else:
        print("\n⏭️  Skipping parsing phase")
    
    # Final statistics
    print("\n" + "="*60)
    print("📈 FINAL STATISTICS")
    print("="*60)
    stats = get_article_stats()
    print(f"Total articles: {stats['total']}")
    print(f"\nBy publication:")
    for pub, count in stats['by_publication'].items():
        print(f"   - {pub}: {count}")
    print(f"\nContent status:")
    print(f"   - With content: {stats['with_content']}")
    print(f"   - Without content: {stats['without_content']}")
    
    # Pipeline completion
    pipeline_end = datetime.now()
    duration = (pipeline_end - pipeline_start).total_seconds()
    print("\n" + "="*60)
    print("✅ PIPELINE COMPLETED")
    print("="*60)
    print(f"End time: {pipeline_end.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total duration: {duration/60:.2f} minutes ({duration:.2f} seconds)")


if __name__ == "__main__":
    # Parse command line arguments
    skip_scraping = "--skip-scraping" in sys.argv
    skip_parsing = "--skip-parsing" in sys.argv
    
    # Extract date_limit argument
    date_limit = None
    for i, arg in enumerate(sys.argv):
        if arg == "--date-limit" and i + 1 < len(sys.argv):
            date_limit = sys.argv[i + 1]
            break
    
    # Extract workers argument (default: 3)
    workers = 3
    for i, arg in enumerate(sys.argv):
        if arg == "--workers" and i + 1 < len(sys.argv):
            try:
                workers = int(sys.argv[i + 1])
                workers = max(1, min(workers, 10))  # Clamp between 1-10
            except ValueError:
                pass
            break
    
    if "--help" in sys.argv or "-h" in sys.argv:
        print("""
News Scraping Pipeline

Usage: python pipeline.py [OPTIONS]

Options:
    --skip-scraping           Skip the scraping phase (ANI, PTI, IANS)
    --skip-parsing            Skip the article parsing/extraction phase
    --date-limit <LIMIT>      Only scrape articles within date range
                              Examples: 1week, 2week, 1month, 2month, 1year
    --workers <N>             Number of parallel workers for parsing (1-10, default: 3)
    --help, -h                Show this help message

Examples:
    python pipeline.py                           # Run full pipeline (3 workers)
    python pipeline.py --workers 5               # Use 5 parallel workers
    python pipeline.py --skip-scraping           # Only parse existing articles
    python pipeline.py --skip-parsing            # Only scrape new URLs
    python pipeline.py --date-limit 1week        # Scrape last week's articles
    python pipeline.py --date-limit 2month --workers 8  # 2 months with 8 workers
    
Standalone scraper usage:
    python ANI.py 1week                          # Scrape ANI only (last week)
    python PTI.py 1month                         # Scrape PTI only (last month)
    python IANS.py 2month                        # Scrape IANS only (last 2 months)
        """)
        sys.exit(0)
    
    run_pipeline(skip_scraping=skip_scraping, skip_parsing=skip_parsing, date_limit=date_limit, workers=workers)
