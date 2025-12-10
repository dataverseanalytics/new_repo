import os
import json
import requests
import time
from difflib import SequenceMatcher
from urllib.parse import urlparse
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.azure import AzureOpenAI
from agno.tools import tool

# ------------------------------
# Load environment variables
# ------------------------------
load_dotenv()

# ==============================
# UTILITY: Company Name & Website Matching
# ==============================
def _normalize_company_name(name: str) -> str:
    """Normalize company name for matching (lowercase, remove special chars)."""
    if not name:
        return ""
    # Remove common suffixes and special characters
    normalized = name.lower().strip()
    for suffix in [' inc', ' pvt', ' ltd', ' corporation', ' corp', ' co', ' llc', ' pllc', ' company']:
        if normalized.endswith(suffix):
            normalized = normalized[:-len(suffix)].strip()
    # Keep only alphanumeric and spaces
    normalized = ''.join(c for c in normalized if c.isalnum() or c.isspace())
    return normalized.strip()

def _extract_domain_from_url(url: str) -> str:
    """Extract domain name from URL (e.g., 'google.com' from 'https://www.google.com/path')."""
    if not url:
        return ""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc or parsed.path
        # Remove 'www.' prefix
        if domain.startswith('www.'):
            domain = domain[4:]
        # Get just the domain without subdomains
        parts = domain.split('.')
        if len(parts) >= 2:
            return '.'.join(parts[-2:]).lower()
        return domain.lower()
    except:
        return ""

def _similarity_score(str1: str, str2: str) -> float:
    """Calculate string similarity score (0.0 to 1.0)."""
    if not str1 or not str2:
        return 0.0
    return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()

def _validate_company_match(company_name: str, extracted_data: dict) -> dict:
    """
    Validate extracted company data:
    1. Match company name with extracted name
    2. Validate data consistency
    3. Add confidence scores
    """
    validation_result = {
        "company_name": extracted_data.get("company_name", ""),
        "company_website": extracted_data.get("company_website", ""),
        "is_valid_match": False,
        "validation_notes": [],
        "extracted_data": extracted_data
    }
    
    extracted_name = extracted_data.get("company_name", "").strip()
    extracted_website = extracted_data.get("company_website", "").strip()
    
    # Normalize for matching
    norm_input_name = _normalize_company_name(company_name)
    norm_extracted_name = _normalize_company_name(extracted_name)
    
    # Check if extracted company name matches input
    if norm_extracted_name:
        name_sim = _similarity_score(norm_input_name, norm_extracted_name)
        validation_result["name_input_match_score"] = round(name_sim, 3)
        
        if name_sim >= 0.8:
            validation_result["is_valid_match"] = True
            validation_result["validation_notes"].append("✅ Company name matches search query")
        elif name_sim >= 0.5:
            validation_result["validation_notes"].append("⚠️ Company name partially matches search query")
        else:
            validation_result["validation_notes"].append("❌ Company name does NOT match search query")
    
    # Website found (no matching required)
    if extracted_website:
        validation_result["validation_notes"].append("✅ Company website found")
    else:
        validation_result["validation_notes"].append("⚠️ No website found")
    
    # Validate contact information
    has_communicator = bool(extracted_data.get("communicator_name") and extracted_data.get("communicator_email"))
    has_marketing = bool(extracted_data.get("marketing_name") and extracted_data.get("marketing_email"))
    has_org_info = bool(extracted_data.get("org_phone") or extracted_data.get("org_street_address"))
    
    if has_communicator:
        validation_result["validation_notes"].append("✅ Corporate communicator info extracted")
    else:
        validation_result["validation_notes"].append("⚠️ Missing corporate communicator details")
    
    if has_marketing:
        validation_result["validation_notes"].append("✅ Marketing team info extracted")
    else:
        validation_result["validation_notes"].append("⚠️ Missing marketing team details")
    
    if has_org_info:
        validation_result["validation_notes"].append("✅ Organization contact info extracted")
    else:
        validation_result["validation_notes"].append("⚠️ Missing organization contact info")
    
    return validation_result

# Load environment variables
APOLLO_API_KEY = os.getenv("APOLLO_API_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
FIRECRAWL_KEY = os.getenv("FIRECRAWL_KEY")
GOOGLE_SEARCH_API_KEY = os.getenv("GOOGLE_SEARCH_API_KEY", "AIzaSyATWq9La62GDvck9jZsz4AyM_scUoFHWLg")
GOOGLE_SEARCH_ENGINE_ID = os.getenv("GOOGLE_SEARCH_ENGINE_ID", "016709297600566185690:o5or3hpbfo0")
COMPANY_NAME = "Provenance AI"

# Warn if API keys are missing
if not APOLLO_API_KEY:
    print("⚠️  WARNING: APOLLO_API_KEY not configured. Apollo API calls will fail.")
    print("   Please set APOLLO_API_KEY environment variable in .env or system.")
if not SERPAPI_KEY:
    print("⚠️  WARNING: SERPAPI_KEY not configured. SerpAPI searches will fail.")
    print("   Please set SERPAPI_KEY environment variable in .env or system.")
if not FIRECRAWL_KEY:
    print("⚠️  WARNING: FIRECRAWL_KEY not configured. Website scraping will fail.")
    print("   Please set FIRECRAWL_KEY environment variable in .env or system.")

AZURE_OPENAI_ENDPOINT = os.getenv("AZURE_OPENAI_ENDPOINT")
AZURE_OPENAI_KEY = os.getenv("AZURE_OPENAI_API_KEY")
AZURE_MODEL = os.getenv("AZURE_OPENAI_DEPLOYMENT")  # gpt-4o-mini
AZURE_API_VERSION = os.getenv("AZURE_API_VERSION")  # 2025-01-01-preview

# ------------------------------
# Tool: fetch raw company data
# ------------------------------
def _fetch_raw_company_data(company_name: str):
    """Fetch raw contacts and organization data from Apollo API (plain function)."""

    # Check if API key is configured
    if not APOLLO_API_KEY:
        print("❌ Apollo API Key not configured")
        print("   Please set APOLLO_API_KEY environment variable")
        return {"contacts": [], "organizations": []}

    # --- Step 1: Fetch contacts ---
    url_contacts = "https://api.apollo.io/api/v1/contacts/search"
    headers = {
        "accept": "application/json",
        "Content-Type": "application/json",
        "x-api-key": APOLLO_API_KEY
    }

    all_contacts = []
    page = 1
    per_page = 50

    while True:
        payload = {
            "q_keywords": company_name,
            "page": page,
            "per_page": per_page,
            "sort_ascending": False
        }
        try:
            response = requests.post(url_contacts, json=payload, headers=headers, timeout=30)
            if response.status_code == 401:
                print("❌ Apollo API Authentication Failed (401)")
                print("   The APOLLO_API_KEY is invalid or expired")
                print("   Please verify your API key in .env or environment variables")
                return {"contacts": [], "organizations": []}
            response.raise_for_status()
        except requests.exceptions.HTTPError as e:
            print(f"❌ Apollo API Error: {e}")
            if response.status_code == 401:
                print("   Unauthorized: Check your APOLLO_API_KEY")
            return {"contacts": [], "organizations": []}
        data = response.json()
        contacts = data.get("contacts", [])
        if not contacts:
            break
        all_contacts.extend(contacts)
        page += 1

    # --- Step 2: Fetch organizations ---
    org_ids = {c.get("organization_id") for c in all_contacts if c.get("organization_id")}
    organizations = []
    for org_id in org_ids:
        url_org = f"https://api.apollo.io/api/v1/organizations/{org_id}"
        response = requests.get(url_org, headers=headers, timeout=30)
        response.raise_for_status()
        org = response.json().get("organization", {})
        if org:
            organizations.append(org)

    return {
        "contacts": all_contacts,
        "organizations": organizations
    }

# Decorate for agent use
@tool
def company_raw_data(company_name: str):
    """Fetch raw contacts and organization data from Apollo API."""
    return _fetch_raw_company_data(company_name)

# ------------------------------
# Tool: SerpAPI for web search (fallback when Apollo fails)
# ------------------------------
def _search_with_serpapi(company_name: str) -> dict:
    """Search company details using SerpAPI."""
    if not SERPAPI_KEY:
        return {"error": "SerpAPI key not configured"}
    
    try:
        url = "https://serpapi.com/search"
        params = {
            "q": f"{company_name} company contact details",
            "api_key": SERPAPI_KEY,
            "num": 10
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        results = []
        for item in data.get("organic_results", [])[:5]:
            results.append({
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet")
            })
        
        return {
            "company_name": company_name,
            "search_results": results,
            "total_results": len(results),
            "source": "SerpAPI"
        }
    except Exception as e:
        print(f"⚠️ SerpAPI search failed: {e}")
        return {"error": str(e)}

def _search_linkedin_url(company_name: str) -> dict:
    """Search for LinkedIn company page URL and LinkedIn profiles."""
    if not SERPAPI_KEY:
        return {"error": "SerpAPI key not configured", "linkedin_url": None, "linkedin_profiles": []}
    
    try:
        linkedin_results = {
            "company_name": company_name,
            "linkedin_url": None,
            "linkedin_profiles": [],
            "all_search_results": []
        }
        
        # Search 1: Direct LinkedIn company page
        print(f"  🔗 Searching: {company_name} linkedin company page...")
        url = "https://serpapi.com/search"
        params = {
            "q": f"site:linkedin.com/company {company_name}",
            "api_key": SERPAPI_KEY,
            "num": 5
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        for item in data.get("organic_results", []):
            result = {
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet"),
                "type": "linkedin_company"
            }
            linkedin_results["all_search_results"].append(result)
            
            # Extract LinkedIn company URL
            link = item.get("link", "")
            if "linkedin.com/company/" in link and not linkedin_results["linkedin_url"]:
                linkedin_results["linkedin_url"] = link
                print(f"    ✅ Found LinkedIn company page: {link}")
        
        # Search 2: LinkedIn employee/people search
        print(f"  🔗 Searching: {company_name} linkedin employees...")
        params["q"] = f"site:linkedin.com/in {company_name}"
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        for item in data.get("organic_results", [])[:5]:
            result = {
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet"),
                "type": "linkedin_profile"
            }
            linkedin_results["all_search_results"].append(result)
            linkedin_results["linkedin_profiles"].append(item.get("link"))
            
        print(f"    ✅ Found {len(linkedin_results['linkedin_profiles'])} LinkedIn profiles")
        
        # Search 3: Generic {company} linkedin search (fallback)
        if not linkedin_results["linkedin_url"]:
            print(f"  🔗 Searching: {company_name} linkedin (generic)...")
            params["q"] = f"{company_name} linkedin"
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            for item in data.get("organic_results", []):
                link = item.get("link", "")
                if "linkedin.com" in link:
                    result = {
                        "title": item.get("title"),
                        "link": link,
                        "snippet": item.get("snippet"),
                        "type": "linkedin_generic"
                    }
                    linkedin_results["all_search_results"].append(result)
                    
                    if "linkedin.com/company/" in link and not linkedin_results["linkedin_url"]:
                        linkedin_results["linkedin_url"] = link
                        print(f"    ✅ Found LinkedIn company page: {link}")
                        break
        
        return linkedin_results
        
    except Exception as e:
        print(f"⚠️ LinkedIn search failed: {e}")
        return {"error": str(e), "linkedin_url": None, "linkedin_profiles": []}

@tool
def serp_company_search(company_name: str):
    """Search company details using SerpAPI as fallback."""
    return _search_with_serpapi(company_name)

# ------------------------------
# Tool: FireCrawl for website scraping
# ------------------------------
def _scrape_company_website(website_url: str) -> dict:
    """Scrape company website using FireCrawl to extract details."""
    if not FIRECRAWL_KEY:
        return {"error": "FireCrawl key not configured"}
    
    try:
        print(f"  🔥 FireCrawl scraping: {website_url}")
        
        # Validate URL
        if not website_url.startswith(('http://', 'https://')):
            website_url = 'https://' + website_url
        
        # FireCrawl API endpoint
        api_url = "https://api.firecrawl.dev/v1/scrape"
        headers = {
            "Authorization": f"Bearer {FIRECRAWL_KEY}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "url": website_url,
            "formats": ["markdown"],  # Simplified format
            "timeout": 30000
        }
        
        try:
            response = requests.post(api_url, json=payload, headers=headers, timeout=60)
            response.raise_for_status()
            data = response.json()
            
            if data.get("success"):
                scraped_data = data.get("data", {})
                result = {
                    "website_url": website_url,
                    "title": scraped_data.get("title", ""),
                    "description": scraped_data.get("description", ""),
                    "content_preview": scraped_data.get("markdown", "")[:1000],
                    "full_content": scraped_data.get("markdown", "")[:5000],
                    "source": "FireCrawl"
                }
                print(f"    ✅ Successfully scraped {website_url}")
                return result
            else:
                error_msg = data.get("error", "Unknown error")
                print(f"    ⚠️ FireCrawl error: {error_msg}")
                return {"error": error_msg}
                
        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code
            if status_code == 400:
                print(f"    ⚠️ Bad Request (400) - URL or payload issue: {website_url}")
            elif status_code == 401:
                print(f"    ⚠️ Unauthorized (401) - Check FireCrawl API key")
            elif status_code == 429:
                print(f"    ⚠️ Rate Limited (429) - Too many requests")
            else:
                print(f"    ⚠️ HTTP Error ({status_code}): {str(e)[:60]}")
            return {"error": f"HTTP {status_code}: {str(e)[:100]}"}
            
    except Exception as e:
        print(f"⚠️ FireCrawl scraping failed: {type(e).__name__}: {str(e)[:80]}")
        return {"error": str(e)}

@tool
def firecrawl_website_scrape(website_url: str):
    """Scrape company website using FireCrawl."""
    return _scrape_company_website(website_url)


    return _fetch_raw_company_data(company_name)

# ------------------------------
# Tool: Google Custom Search for Founders/CEOs
# NOTE: Google API quota exhausted - returning empty results
# The agent will rely on Apollo API data which doesn't have quota limits
# ------------------------------
def _search_founder_details(company_name: str) -> dict:
    """Search for founder, CEO, and team members with contact details using SerpAPI."""
    if not SERPAPI_KEY:
        return {"error": "SerpAPI key not configured", "founders": [], "ceo": {}, "team": []}
    
    try:
        search_results = {
            "company_name": company_name,
            "founders": [],
            "ceo": {},
            "corporate_communicator": {},
            "marketing_team": {},
            "team_members": [],
            "all_results": []
        }
        
        # Limited search queries to avoid rate limiting
        search_queries = [
            f"{company_name} founder CEO contact",
            f"{company_name} communicator PR manager",
            f"{company_name} marketing manager"
        ]
        
        url = "https://serpapi.com/search"
        
        for query in search_queries:
            try:
                params = {
                    "q": query,
                    "api_key": SERPAPI_KEY,
                    "num": 5
                }
                
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                results = data.get('organic_results', [])
                print(f"    ✅ Found {len(results)} results for: {query}")
                
                for item in results[:3]:
                    result = {
                        "title": item.get("title", ""),
                        "link": item.get("link", ""),
                        "snippet": item.get("snippet", ""),
                        "source": "Google Search",
                        "query": query
                    }
                    search_results["all_results"].append(result)
                    
            except Exception as e:
                print(f"    ⚠️ Error searching '{query}': {str(e)[:50]}")
                continue
        
        return search_results
        
    except Exception as e:
        print(f"⚠️ Founder search failed: {e}")
        return {"error": str(e), "founders": [], "ceo": {}, "team": []}

@tool
def search_founder_details(company_name: str):
    """Search for founder, CEO, and team member details with contact information."""
    return _search_founder_details(company_name)

# ------------------------------
# Agent Setup with Azure OpenAI
# ------------------------------
ai_agent = Agent(
    model=AzureOpenAI(
        id=AZURE_MODEL,
        api_key=AZURE_OPENAI_KEY,
        api_version=AZURE_API_VERSION,
        azure_endpoint=AZURE_OPENAI_ENDPOINT,
        temperature=0
    ),
    tools=[company_raw_data, search_founder_details, serp_company_search, firecrawl_website_scrape],
)

# Alias for pipeline import
company_intel_agent = ai_agent

# ------------------------------
# Function: Get company data as JSON (for pipeline use)
# Multi-stage: Apollo → SerpAPI → FireCrawl
# ------------------------------
def get_company_data_json(company_name: str) -> dict:
    """
    Get company data in JSON format for database insertion.
    Multi-stage approach (PRIORITY ORDER):
    1. Try Apollo API first (HIGHEST PRIORITY - most accurate B2B data)
    2. If Apollo fails, search for LinkedIn company URL
    3. Then use SerpAPI web search as fallback
    4. Finally use FireCrawl to scrape company website
    """
    try:
        print(f"\n🔍 PRIORITY 1: Fetching data from Apollo API for '{company_name}'...")
        raw_data = _fetch_raw_company_data(company_name)
        
        # Check if we found any contacts
        contacts_found = len(raw_data.get("contacts", [])) > 0
        orgs_found = len(raw_data.get("organizations", [])) > 0
        
        # If Apollo has data, use it and don't need to search further
        if contacts_found and orgs_found:
            print(f"✅ Apollo API: Found {len(raw_data.get('contacts', []))} contacts and {len(raw_data.get('organizations', []))} organizations")
            print(f"✅ Using Apollo data (highest accuracy) - skipping other sources")
            
            # Still search for LinkedIn URL to enrich the data
            print(f"\n🔍 SUPPLEMENTARY: Searching for LinkedIn company URL...")
            linkedin_data = _search_linkedin_url(company_name)
            linkedin_url = linkedin_data.get("linkedin_url")
            linkedin_profiles = linkedin_data.get("linkedin_profiles", [])
            
            if linkedin_url:
                print(f"  ✅ LinkedIn URL found: {linkedin_url}")
            else:
                print(f"  ⚠️ LinkedIn company page not found")
            
            # Add LinkedIn data to raw_data
            raw_data["linkedin_url"] = linkedin_url
            raw_data["linkedin_profiles"] = linkedin_profiles
        else:
            # ONLY if Apollo has NO data, then use other sources
            print(f"⚠️ Apollo API: No data found for '{company_name}'")
            
            # PRIORITY 2: Search for LinkedIn company URL
            print(f"\n🔍 PRIORITY 2: Searching for LinkedIn company page URL...")
            linkedin_data = _search_linkedin_url(company_name)
            linkedin_url = linkedin_data.get("linkedin_url")
            linkedin_profiles = linkedin_data.get("linkedin_profiles", [])
            
            if linkedin_url:
                print(f"  ✅ LinkedIn URL found: {linkedin_url}")
            else:
                print(f"  ⚠️ LinkedIn company page not found")
            
            # Add LinkedIn data to raw_data for processing
            raw_data["linkedin_url"] = linkedin_url
            raw_data["linkedin_profiles"] = linkedin_profiles
            
            # PRIORITY 3: Fallback to SerpAPI
            print(f"\n🔍 PRIORITY 3: Searching with SerpAPI...")
            serp_data = _search_with_serpapi(company_name)
            
            if serp_data.get("search_results"):
                print(f"✅ SerpAPI: Found {len(serp_data.get('search_results', []))} search results")
                # Get the most relevant search result (likely company website)
                first_result = serp_data.get("search_results", [{}])[0]
                website_url = first_result.get("link")
                
                # PRIORITY 4: Scrape website with FireCrawl (NOT LinkedIn)
                if website_url and "linkedin.com" not in website_url:
                    print(f"\n🔍 PRIORITY 4: Scraping website with FireCrawl: {website_url}")
                    firecrawl_data = _scrape_company_website(website_url)
                    
                    if not firecrawl_data.get("error"):
                        print(f"✅ FireCrawl: Successfully scraped {website_url}")
                        raw_data["website_scraped"] = firecrawl_data
                        # Add website to raw_data so agent can use it
                        raw_data["website_url"] = website_url
                    else:
                        print(f"⚠️ FireCrawl: Failed to scrape website")
            else:
                print(f"⚠️ SerpAPI: No search results found")
                print(f"⚠️ Final result: Cannot find data for '{company_name}'")
                # Even if we can't find anything, we might have LinkedIn data
                if not linkedin_url:
                    return {}

        # Get founder/CEO details from web search (supplementary data)
        print(f"\n🔍 SUPPLEMENTARY: Searching for founder/CEO/team details...")
        founder_search = _search_founder_details(company_name)

        # Prepare instruction for Azure OpenAI to map fields
        # Include FireCrawl data if we scraped the website
        firecrawl_info = raw_data.get("website_scraped", {})
        firecrawl_text = ""
        if firecrawl_info:
            firecrawl_text = "\nWebsite Content (from FireCrawl scrape):\n" + json.dumps(firecrawl_info)

        # Build instruction without f-string to avoid format specifier issues
        instruction = """You are given raw company data, LinkedIn URL, web search results, and optionally website content scraped with FireCrawl.
Extract and map this data to the following JSON schema for database insertion:

company_name VARCHAR(255),
company_website VARCHAR(500),
communicator_name VARCHAR(255),
communicator_designation VARCHAR(255),
communicator_contact VARCHAR(50),
communicator_email VARCHAR(255),
communicator_linkedin VARCHAR(500),
communicator_location VARCHAR(255),
marketing_name VARCHAR(255),
marketing_designation VARCHAR(255),
marketing_contact VARCHAR(50),
marketing_email VARCHAR(255),
marketing_linkedin VARCHAR(500),
marketing_location VARCHAR(255),
founder_name TEXT,
founder_designation TEXT,
founder_contact TEXT,
founder_email TEXT,
founder_linkedin TEXT,
other_contacts JSONB,
org_industry VARCHAR(255),
org_employee_headcount VARCHAR(100),
org_annual_revenue BIGINT,
org_annual_revenue_printed VARCHAR(100),
org_total_funding VARCHAR(100),
org_founded_year INTEGER,
org_street_address TEXT,
org_city VARCHAR(255),
org_state VARCHAR(255),
org_postal_code VARCHAR(50),
org_country VARCHAR(255),
org_location VARCHAR(255),
org_description TEXT,
org_linkedin_url VARCHAR(500),
org_phone VARCHAR(50)

Return ONLY the JSON with these fields filled based on the available data.

Apollo Raw Data (HIGHEST PRIORITY - Most Accurate):
""" + json.dumps(raw_data) + """

Web Search Results (SerpAPI - Supplementary):
""" + json.dumps(founder_search) + """

""" + firecrawl_text + """

CRITICAL EXTRACTION INSTRUCTIONS:

PRIORITY ORDER FOR DATA EXTRACTION:
1. **Apollo API Data** - Use this FIRST (contacts, organizations, company details)
2. **Web Search Results** - Use as supplementary for missing fields
3. **Website Content** - Use for additional details
4. **LinkedIn Data** - Use for profile enrichment

PRIORITY 1: Find ALL Contact Details - Search the data for:
   - Phone/Mobile numbers (extract all mentioned)
   - Email addresses (all corporate emails)
   - LinkedIn profile URLs (for each person)
   - Full names and designations

PRIORITY 2: Extract org_linkedin_url from the LinkedIn search data!
   - org_linkedin_url: The company's LinkedIn company page URL
   - This comes from "linkedin_url" in the search results

For BUSINESS COMPANIES - Extract in this order:

1. FOUNDER/FOUNDER(S) & CEO (from Apollo data first, then web search):
   - Check Apollo contacts for founder/CEO information
   - If not in Apollo, search web results for founder/CEO information
   - Extract: FULL NAME, designation, email, phone/mobile number, LinkedIn URL, location
   
2. CORPORATE COMMUNICATOR (PR Manager, Communications Manager):
   - From Apollo data first, then web search results
   - Extract: FULL NAME, designation, email, phone/mobile, LinkedIn URL, location
   
3. MARKETING TEAM (Head of Marketing, Marketing Manager):
   - From Apollo data first, then web search results
   - Extract: FULL NAME, designation, email, phone/mobile, LinkedIn URL, location
   
4. ORGANIZATION/COMPANY DETAILS:
   - From Apollo organization data first (most accurate)
   - Supplement with web search and website content if needed
   - org_linkedin_url: Company LinkedIn page
   - org_phone: Main company phone number
   - Full address: street, city, state, postal code, country
   - Industry, headcount, revenue
   
5. OTHER CONTACTS (Sales, Operations, HR, Directors, VPs):
   - Extract ALL remaining team members from Apollo data first
   - Supplement with web search if needed
   - Return as JSON ARRAY with contact objects
   - Include at least 3-5 additional contacts if available

EXTRACTION RULES:
- ALWAYS prefer Apollo data over web search results
- If Apollo has data for a field, use it
- Only use web search/website data for fields missing from Apollo
- Extract all phone numbers and mobile numbers found
- Extract corporate email addresses
- Extract LinkedIn profile URLs
- Return consistent contact information"""

        # Ask Azure OpenAI to process and map
        mapped_output = ai_agent.run(instruction)

        # Extract content from RunOutput and return the mapped JSON
        if hasattr(mapped_output, 'content'):
            output_str = mapped_output.content
        else:
            output_str = str(mapped_output)
        
        # Strip markdown code blocks if present
        if output_str.startswith("```"):
            output_str = output_str.strip()
            if output_str.startswith("```json"):
                output_str = output_str[7:]
            elif output_str.startswith("```"):
                output_str = output_str[3:]
            if output_str.endswith("```"):
                output_str = output_str[:-3]
            output_str = output_str.strip()
        
        # Try to parse as JSON
        try:
            output_json = json.loads(output_str)
            
            # Validate company name and data
            validation = _validate_company_match(company_name, output_json)
            
            print(f"\n📊 VALIDATION REPORT for '{company_name}':")
            for note in validation['validation_notes']:
                print(f"   {note}")
            
            # Return the extracted data with validation
            return output_json
            
        except json.JSONDecodeError as json_err:
            # If not valid JSON, return empty dict
            print(f"❌ JSON parsing error: {json_err}")
            print(f"   Output was: {output_str[:200]}")
            return {}

    except Exception as e:
        print(f"❌ Error getting company data: {e}")
        import traceback
        traceback.print_exc()
        return {}

# Alias for pipeline import
get_company_research = get_company_data_json

# ------------------------------
# Run: get raw data + let Azure model map to DB schema
# ------------------------------
# Run: get raw data + let Azure model map to DB schema
# ------------------------------
if __name__ == "__main__":
    try:
        print(f"\n🔍 Stage 1: Fetching data from Apollo API for '{COMPANY_NAME}'...")
        raw_data = _fetch_raw_company_data(COMPANY_NAME)
        
        # Check if we found any contacts
        contacts_found = len(raw_data.get("contacts", [])) > 0
        orgs_found = len(raw_data.get("organizations", [])) > 0
        
        # If Apollo has data, use it
        if contacts_found and orgs_found:
            print(f"✅ Apollo API: Found {len(raw_data.get('contacts', []))} contacts and {len(raw_data.get('organizations', []))} organizations")
        else:
            # Stage 2: Fallback to SerpAPI
            print(f"⚠️ Apollo API: No data found for '{COMPANY_NAME}'")
            print(f"🔍 Stage 2: Searching with SerpAPI...")
            serp_data = _search_with_serpapi(COMPANY_NAME)
            
            if serp_data.get("search_results"):
                print(f"✅ SerpAPI: Found {len(serp_data.get('search_results', []))} search results")
                # Get the most relevant search result (likely company website)
                first_result = serp_data.get("search_results", [{}])[0]
                website_url = first_result.get("link")
                
                # Stage 3: Scrape website with FireCrawl
                if website_url:
                    print(f"🔍 Stage 3: Scraping website with FireCrawl: {website_url}")
                    firecrawl_data = _scrape_company_website(website_url)
                    
                    if not firecrawl_data.get("error"):
                        print(f"✅ FireCrawl: Successfully scraped {website_url}")
                        raw_data["website_scraped"] = firecrawl_data
                        # Add website to raw_data so agent can use it
                        raw_data["website_url"] = website_url
                    else:
                        print(f"⚠️ FireCrawl: Failed to scrape website")
            else:
                print(f"⚠️ SerpAPI: No search results found")

        # Step 2: Get founder/CEO details from Google Search
        founder_search = _search_founder_details(COMPANY_NAME)

        # Step 3: Prepare instruction for Azure OpenAI to map fields
        # Include FireCrawl data if we scraped the website
        firecrawl_info = raw_data.get("website_scraped", {})
        firecrawl_text = f"""
Website Content (from FireCrawl scrape):
{json.dumps(firecrawl_info)}
""" if firecrawl_info else ""

        instruction = f"""
You are given raw company data, web search results, and optionally website content scraped with FireCrawl.
Extract and map this data to the following JSON schema for database insertion:

company_name VARCHAR(255),
company_website VARCHAR(500),
communicator_name VARCHAR(255),
communicator_designation VARCHAR(255),
communicator_contact VARCHAR(50),
communicator_email VARCHAR(255),
communicator_linkedin VARCHAR(500),
communicator_location VARCHAR(255),
marketing_name VARCHAR(255),
marketing_designation VARCHAR(255),
marketing_contact VARCHAR(50),
marketing_email VARCHAR(255),
marketing_linkedin VARCHAR(500),
marketing_location VARCHAR(255),
founder_name TEXT,
founder_designation TEXT,
founder_contact TEXT,
founder_email TEXT,
founder_linkedin TEXT,
other_contacts JSONB,
org_industry VARCHAR(255),
org_employee_headcount VARCHAR(100),
org_annual_revenue BIGINT,
org_annual_revenue_printed VARCHAR(100),
org_total_funding VARCHAR(100),
org_founded_year INTEGER,
org_street_address TEXT,
org_city VARCHAR(255),
org_state VARCHAR(255),
org_postal_code VARCHAR(50),
org_country VARCHAR(255),
org_location VARCHAR(255),
org_description TEXT,
org_linkedin_url VARCHAR(500),
org_phone VARCHAR(50)

Return ONLY the JSON with these fields filled based on the available data.

Apollo Raw Data:
{json.dumps(raw_data)}

Web Search Results (SerpAPI):
{json.dumps(founder_search)}

{firecrawl_text}

CRITICAL EXTRACTION INSTRUCTIONS:

For BUSINESS COMPANIES:
1. **Corporate Communicator** (PR Manager, Communications Manager, Public Relations Manager):
   - Extract FULL NAME, designation/title, email, phone, LinkedIn profile URL, location
2. **Marketing Team** (Marketing Manager, Head of Marketing, Marketing Lead):
   - Extract FULL NAME, designation/title, email, phone, LinkedIn profile URL, location
3. **Founder/CEO Information**:
   - Extract FULL NAME, designation, contact details
4. **Other Contacts** (Sales Manager, Operations Manager, HR Manager, VP, Director, etc.):
   - Extract ALL remaining people: FULL NAME, designation, email, phone, LinkedIn
   - Return as JSON ARRAY with at least 3-5 contacts, each with name, designation, email, phone, linkedin fields
5. **Company Contact Details**:
   - Main phone number (customer service or reception)
   - LinkedIn company page URL
   - Complete office address: street, city, state, postal code, country

For NON-BUSINESS ENTITIES (Institutes, Universities, NGOs, Government):
1. **Key Personnel** (Dean, Director, Principal, Executive Director, Communications Officer):
   - Extract FULL NAME, designation, department, email, phone, LinkedIn
2. **Faculty/Staff from News Articles or Website**:
   - Extract ALL people mentioned: FULL NAME, designation, email, phone, LinkedIn
   - Include additional staff in other_contacts JSON array
3. **Organization Details**:
   - Type (Institute/University/NGO/Government Agency)
   - Main contact phone and email
   - Complete location and address

Return ONLY valid JSON with no markdown, no code blocks, just the plain JSON object.
"""

        # Step 4: Ask Azure OpenAI to process and map
        mapped_output = ai_agent.run(instruction)

        # Step 5: Extract content from RunOutput and display the mapped JSON
        if hasattr(mapped_output, 'content'):
            output_str = mapped_output.content
            
            # Strip markdown code blocks if present
            if output_str.startswith("```"):
                # Remove ```json or ``` from start and ``` from end
                output_str = output_str.strip()
                if output_str.startswith("```json"):
                    output_str = output_str[7:]  # Remove ```json
                elif output_str.startswith("```"):
                    output_str = output_str[3:]  # Remove ```
                if output_str.endswith("```"):
                    output_str = output_str[:-3]  # Remove trailing ```
                output_str = output_str.strip()
            
            try:
                # Try to parse as JSON if it's valid JSON
                output_json = json.loads(output_str)
                
                # Add validation and matching
                validation = _validate_company_match(COMPANY_NAME, output_json)
                
                print(json.dumps(output_json, indent=2))
                
                print("\n" + "="*70)
                print("📊 VALIDATION REPORT:")
                print("="*70)
                print(f"Search Query: '{COMPANY_NAME}'")
                print(f"Extracted Company: '{output_json.get('company_name')}'")
                print(f"Company Website: {output_json.get('company_website')}")
                print(f"\nValidation Notes:")
                for note in validation['validation_notes']:
                    print(f"  {note}")
                
            except json.JSONDecodeError:
                # If not valid JSON, just print the string
                print(output_str)
        else:
            # Fallback: just print the object
            print(mapped_output)
        print("\n✅ Data fetched and mapped successfully!")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

