# News Scraping & Company Intelligence Pipeline

Automated web scraping pipeline for news articles with AI-powered company extraction and comprehensive contact research. Scrapes articles from ANI, PTI, and IANS news agencies, extracts company names using Mistral AI, and researches contact details using OpenAI GPT-4o with SerpAPI and Crunchbase integration.

## 🎯 Overview

### Pipeline Components

1. **News Scrapers** - Collect articles from ANI, PTI, and IANS (BusinessWire, PRNewswire, etc.)
2. **Article Parser** - Dual parsing with Newspaper3k + BeautifulSoup for robust content extraction
3. **AI Company Extraction** - Mistral AI (ministral-3b-2512) identifies company names from article content
4. **Agent Research** - OpenAI GPT-4o agent searches for:
   - Company website
   - Corporate communicator (name, designation, contact, email, LinkedIn, location)
   - Marketing team (name, designation, contact, email, LinkedIn, location)
   - Founders (name, designation, contact, email, LinkedIn)
5. **PostgreSQL Storage** - All data stored in normalized flat columns (no JSON)

### Key Features

- ✅ **Parallel Processing** - ThreadPoolExecutor for concurrent article processing
- ✅ **AI-Powered Analysis** - Mistral AI + OpenAI GPT-4o for intelligent data extraction
- ✅ **Comprehensive Research** - Unlimited agent searches for thorough contact discovery
- ✅ **Normalized Schema** - 44 flat columns for complete company intelligence
- ✅ **Multiple Export Formats** - CSV and Excel (with multiple sheets)
- ✅ **Daily Rotating Logs** - Separate logs for pipeline, AI analysis, and errors
- ✅ **Smart Deduplication** - URL-based duplicate detection
- ✅ **Robust Error Handling** - Pipeline continues on individual failures

## 🗄️ PostgreSQL Database Schema

### Database Configuration

```bash
# Database: compititor_search
# Host: localhost
# Port: 5432
# User: myuser
```

### Complete Table Schema

```sql
CREATE TABLE IF NOT EXISTS articles (
    -- Primary Key
    id SERIAL PRIMARY KEY,
    
    -- Article Metadata
    publication_name VARCHAR(100),      -- ANI, PTI, or IANS
    competitor VARCHAR(200),            -- Source category (businesswire-india, etc.)
    main_url TEXT,                      -- Original topic/category URL
    article_url TEXT UNIQUE,            -- Individual article URL (unique constraint)
    title TEXT,                         -- Article headline
    publish_date TIMESTAMP,             -- Publication timestamp
    content TEXT,                       -- Full article content
    
    -- Company Information (AI Extracted)
    company_name VARCHAR(255),          -- Extracted company name
    company_website VARCHAR(500),       -- Company website URL
    
    -- Corporate Communicator Details
    communicator_name VARCHAR(255),     -- Full name
    communicator_designation VARCHAR(255),  -- Job title (e.g., PR Manager)
    communicator_contact VARCHAR(50),   -- Phone number
    communicator_email VARCHAR(255),    -- Email address
    communicator_linkedin VARCHAR(500), -- LinkedIn profile URL
    communicator_location VARCHAR(255), -- City, Country
    
    -- Marketing Team Details
    marketing_name VARCHAR(255),        -- Full name
    marketing_designation VARCHAR(255), -- Job title (e.g., Marketing Head)
    marketing_contact VARCHAR(50),      -- Phone number
    marketing_email VARCHAR(255),       -- Email address
    marketing_linkedin VARCHAR(500),    -- LinkedIn profile URL
    marketing_location VARCHAR(255),    -- City, Country
    
    -- Founder Details
    founder_name TEXT,                  -- Founder names
    founder_designation TEXT,           -- Titles (Founder, CEO, Co-Founder)
    founder_contact TEXT,               -- Phone numbers
    founder_email TEXT,                 -- Email addresses
    founder_linkedin TEXT,              -- LinkedIn URLs
    
    -- Additional Contacts
    other_contacts JSONB,               -- Additional team members (JSON array)
    
    -- Organization Details
    org_industry VARCHAR(255),          -- Industry/Sector
    org_employee_headcount VARCHAR(100),-- Number of employees
    org_annual_revenue BIGINT,          -- Revenue in numeric format
    org_annual_revenue_printed VARCHAR(100), -- Revenue as text (e.g., "$10M")
    org_total_funding VARCHAR(100),     -- Total funding raised
    org_founded_year INTEGER,           -- Year founded
    
    -- Organization Address
    org_street_address TEXT,            -- Street address
    org_city VARCHAR(255),              -- City
    org_state VARCHAR(255),             -- State/Region
    org_postal_code VARCHAR(50),        -- Postal code
    org_country VARCHAR(255),           -- Country
    org_location VARCHAR(255),          -- Full location (City, Country)
    
    -- Organization Contact & Description
    org_description TEXT,               -- Company description
    org_linkedin_url VARCHAR(500),      -- LinkedIn company page URL
    org_phone VARCHAR(50),              -- Main company phone number
    
    -- Timestamps
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for Performance
CREATE INDEX IF NOT EXISTS idx_article_url ON articles(article_url);
CREATE INDEX IF NOT EXISTS idx_publication_name ON articles(publication_name);
CREATE INDEX IF NOT EXISTS idx_publish_date ON articles(publish_date);
CREATE INDEX IF NOT EXISTS idx_company_name ON articles(company_name);
CREATE INDEX IF NOT EXISTS idx_communicator_email ON articles(communicator_email);
CREATE INDEX IF NOT EXISTS idx_marketing_email ON articles(marketing_email);
```

**Total Columns**: 44 (expanded from 27 to include full organization data)

## 📦 Installation & Setup

### 1. System Requirements

- Python 3.10+
- PostgreSQL 14+
- 4GB RAM minimum
- Internet connection for API access

### 2. PostgreSQL Database Setup

```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt update
sudo apt install postgresql postgresql-contrib

# Start PostgreSQL service
sudo systemctl start postgresql
sudo systemctl enable postgresql

# Create database and user
sudo -u postgres psql

# In PostgreSQL prompt:
CREATE DATABASE compititor_search;
CREATE USER myuser WITH PASSWORD 'yourpassword';
GRANT ALL PRIVILEGES ON DATABASE compititor_search TO myuser;
\q
```

### 3. Python Environment Setup

```bash
# Navigate to project directory
cd /home/parth/Desktop/Learning/NR/WebScraping

# Create virtual environment
python3 -m venv env

# Activate environment
source env/bin/activate

# Install dependencies
pip install playwright psycopg2-binary python-dotenv \
    newspaper3k beautifulsoup4 lxml python-dateutil \
    mistralai agno openai httpx

# Install Playwright browser
playwright install chromium
```

### 4. Environment Configuration

Create `.env` file in project root:

```env
# PostgreSQL Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=compititor_search
DB_USER=myuser
DB_PASSWORD=yourpassword

# Mistral AI - Company Name Extraction
MISTRAL_API_KEY=your_mistral_api_key_here

# OpenAI - Agent Research (GPT-4o-mini)
OPENAI_API_KEY=your_openai_api_key_here

# SerpAPI - Google Search for Contact Discovery
SERPAPI_KEY=your_serpapi_key_here

# Crunchbase API via RapidAPI - Company Data
CRUNCHBASE_RAPIDAPI_KEY=your_rapidapi_key_here
CRUNCHBASE_RAPIDAPI_HOST=crunchbase4.p.rapidapi.com
```

### 5. Initialize Database Schema

```bash
# Create tables and indexes
python config/db_config.py
```

Expected output:
```
Testing PostgreSQL connection...
PostgreSQL version: PostgreSQL 14.x ...
✅ Connection successful!
Setting up PostgreSQL database schema...
✅ PostgreSQL database schema setup complete!
```

### 6. Verify Installation

```bash
# Test database connection
python -c "from config.db_config import db; conn = db.get_connection(); print('✅ DB Connected')"

# Test AI modules
python -c "from utils.ai_analysis import CompanyNameAnalyzer; print('✅ Mistral AI Ready')"
python -c "from agents.Agent import company_intel_agent; print('✅ OpenAI Agent Ready')"
```

## 🚀 Usage

### Run Complete Pipeline

Scrape articles, extract content, identify companies, and research contacts:

```bash
# Activate environment
source env/bin/activate

# Run full pipeline (scraping + parsing + AI analysis + agent research)
python pipeline.py
```

### Pipeline Options

```bash
# Skip scraping (only parse existing URLs)
python pipeline.py --skip-scraping

# Skip parsing (only scrape new URLs)
python pipeline.py --skip-parsing

# Limit date range (only scrape articles from last N days)
python pipeline.py --date-limit 7

# Control parallel workers (1-10, default: 3)
python pipeline.py --workers 5

# View all options
python pipeline.py --help
```



### Export & Management Scripts

#### CSV Export
```bash
# Export all data to CSV (44 columns)
python scripts/export_to_csv.py

# Custom filename
python scripts/export_to_csv.py my_companies.csv
```

#### Excel Export (Recommended)
```bash
# Export to Excel with 4 sheets: Complete Data | Contacts | Company Info | Articles
python scripts/export_to_excel.py

# Custom filename
python scripts/export_to_excel.py my_companies.xlsx
```

**Excel Sheets:**
- **Complete Data**: All 44 columns, complete records
- **Contacts**: Contact information (communicator, marketing, founder, other_contacts)
- **Company Info**: Organization details, address, industry, funding
- **Articles**: Source articles, publication, dates, content

#### Other Management Scripts
```bash
# Clear all articles from database (requires confirmation)
python scripts/clear_database.py

# Run database migrations
python migrations/drop_json_columns.py
python migrations/update_founder_columns.py
```

## 🔄 Complete Pipeline Flow

### Stage 1: Database Initialization
1. Load environment variables from `.env`
2. Connect to PostgreSQL database
3. Create `articles` table with 44 columns (article metadata, company info, contacts, organization details, address)
4. Create indexes for performance (URL, publication, date, company name, emails)

### Stage 2: News Scraping (Sequential)
**ANI Scraper** - `scrapers/ANI.py`
- Topics: BusinessWire India, PRNewswire, GlobeNewswire, etc.
- Pagination: Loads multiple pages with AJAX scrolling
- Stores: `publication_name`, `competitor`, `article_url`, `main_url`

**PTI Scraper** - `scrapers/PTI.py`
- Topics: Press releases from PTI News
- Date filtering: Last 30 days
- Immediate parsing callback for each article

**IANS Scraper** - `scrapers/IANS.py`
- Topics: BusinessWire, PR Newswire, VMPL
- Pagination: Multiple pages per topic
- Immediate parsing callback

### Stage 3: Article Content Extraction (Parallel)
**Dual Parsing Strategy** - `utils/article_parsing.py`

1. **Primary: Newspaper3k**
   ```python
   article = Article(url)
   article.download()
   article.parse()
   content = article.text
   ```

2. **Fallback: BeautifulSoup**
   - Playwright renders JavaScript
   - BeautifulSoup extracts from specific selectors
   - Site-specific parsing logic

3. **Date Extraction**
   - Searches `<time>`, `<meta>` tags
   - Regex patterns for date strings
   - dateutil parser for normalization

### Stage 4: AI Company Extraction
**Mistral AI Analysis** - `utils/ai_analysis.py`

```python
model: ministral-3b-2512
input: article content (first 4000 chars)
output: ["Company Name 1", "Company Name 2"]
```

Prompt:
```
Extract all company names mentioned in this article.
Return ONLY a JSON array of company names.
```

### Stage 5: Agent Contact Research
**OpenAI GPT-4o Agent** - `agents/Agent.py`

**Tools Available:**
- `serpapi_search(query, num=10)` - Google search via SerpAPI
- `crunchbase_company(domain)` - Company data via Crunchbase API

**Research Strategy:**
1. Search "[Company] official website" → Extract domain
2. Search "[Company] LinkedIn company page" → Basic info
3. Search "[Company] corporate communications team LinkedIn"
4. Search "[Company] marketing team LinkedIn"
5. Search "[Company] founders CEO LinkedIn"
6. Search "[Company] contact information email phone"
7. Call Crunchbase API with company domain

**No restrictions** - Agent uses as many searches as needed for thorough research

**Output Format:**
```json
{
  "company_name": "Company Name",
  "website": "https://example.com",
  "corporate_communicator": {
    "found": true,
    "name": "John Doe",
    "designation": "Head of Corporate Communications",
    "contact_number": "+91-9876543210",
    "email": "john.doe@example.com",
    "linkedin_url": "https://linkedin.com/in/johndoe",
    "location": "Mumbai, India"
  },
  "marketing_team": { ... },
  "founders": [
    {
      "name": "Jane Smith",
      "designation": "Founder & CEO",
      "contact_number": "+91-9876543211",
      "email": "jane@example.com",
      "linkedin_url": "https://linkedin.com/in/janesmith"
    }
  ]
}
```

### Stage 6: Database Storage
**Normalized Columns** - All data stored in flat structure:

```sql
UPDATE articles SET
    title = %s,
    publish_date = %s,
    content = %s,
    company_name = %s,
    company_website = %s,
    communicator_name = %s,
    communicator_designation = %s,
    communicator_contact = %s,
    communicator_email = %s,
    communicator_linkedin = %s,
    communicator_location = %s,
    marketing_name = %s,
    marketing_designation = %s,
    marketing_contact = %s,
    marketing_email = %s,
    marketing_linkedin = %s,
    marketing_location = %s,
    founder_name = %s,
    founder_designation = %s,
    founder_contact = %s,
    founder_email = %s,
    founder_linkedin = %s
WHERE id = %s
```

### Stage 7: Logging & Monitoring
**Daily Rotating Logs** - `logs/` directory

- `pipeline_YYYYMMDD.log` - Main execution flow
- `ai_analysis_YYYYMMDD.log` - Mistral AI API calls
- `errors_YYYYMMDD.log` - Error tracking

**Log Format:**
```
HH:MM:SS | LEVEL | Message
08:57:51 | INFO | PostgreSQL connection: myuser@localhost:5432/compititor_search
08:57:52 | INFO | Agent research started for: MOVIN
08:58:51 | INFO | Agent research completed for: MOVIN
```

## 📊 Database Queries & Analysis

### Basic Queries

```sql
-- Count total articles
SELECT COUNT(*) FROM articles;

-- Articles by publication
SELECT publication_name, COUNT(*) as count
FROM articles
GROUP BY publication_name
ORDER BY count DESC;

-- Articles with company data
SELECT COUNT(*) FROM articles WHERE company_name IS NOT NULL;

-- Recent articles with full data
SELECT 
    publication_name,
    title,
    company_name,
    company_website,
    communicator_name,
    founder_name
FROM articles
WHERE company_name IS NOT NULL
ORDER BY scraped_at DESC
LIMIT 20;
```

### Contact Discovery Analytics

```sql
-- Articles with corporate communicator found
SELECT COUNT(*) FROM articles 
WHERE communicator_name IS NOT NULL 
AND communicator_name != 'Not Available';

-- Articles with marketing contacts found
SELECT COUNT(*) FROM articles 
WHERE marketing_name IS NOT NULL 
AND marketing_name != 'Not Available';

-- Articles with founder information
SELECT COUNT(*) FROM articles 
WHERE founder_name IS NOT NULL 
AND founder_name != 'Not Available';

-- Complete contact profile (all three categories found)
SELECT 
    company_name,
    company_website,
    communicator_name,
    communicator_email,
    marketing_name,
    marketing_email,
    founder_name,
    founder_email
FROM articles
WHERE company_name IS NOT NULL
    AND communicator_name IS NOT NULL
    AND marketing_name IS NOT NULL
    AND founder_name IS NOT NULL;
```

### Company-Specific Queries

```sql
-- Find specific company
SELECT * FROM articles 
WHERE company_name ILIKE '%company_name%';

-- Companies with LinkedIn profiles
SELECT 
    company_name,
    communicator_linkedin,
    marketing_linkedin,
    founder_linkedin
FROM articles
WHERE communicator_linkedin IS NOT NULL 
   OR marketing_linkedin IS NOT NULL 
   OR founder_linkedin IS NOT NULL;

-- Companies by location
SELECT 
    company_name,
    communicator_location,
    marketing_location
FROM articles
WHERE communicator_location IS NOT NULL
   OR marketing_location IS NOT NULL;
```

### Export to CSV via psql

```bash
# Connect to database
psql -U myuser -d compititor_search

# Export all data
\copy (SELECT * FROM articles WHERE company_name IS NOT NULL) TO '/tmp/articles_export.csv' CSV HEADER;

# Export specific columns
\copy (SELECT company_name, company_website, communicator_name, communicator_email, founder_name, founder_email FROM articles WHERE company_name IS NOT NULL) TO '/tmp/contacts_export.csv' CSV HEADER;
```

### Python Export Script

```bash
# Export to CSV using provided script
python scripts/export_to_csv.py output.csv
```

Exports 26 columns:
- ID, Publication, Competitor, Article URL, Title, Publish Date
- Company Name, Company Website
- Communicator (6 fields), Marketing (6 fields), Founder (5 fields)
- Scraped At

## 🔧 Configuration Details

### Environment Variables (.env)

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `DB_HOST` | ✅ Yes | PostgreSQL server host | `localhost` |
| `DB_PORT` | ✅ Yes | PostgreSQL server port | `5432` |
| `DB_NAME` | ✅ Yes | Database name | `compititor_search` |
| `DB_USER` | ✅ Yes | Database username | `myuser` |
| `DB_PASSWORD` | ✅ Yes | Database password | `yourpassword` |
| `MISTRAL_API_KEY` | ✅ Yes | Mistral AI API key | `kZGz040...` |
| `OPENAI_API_KEY` | ✅ Yes | OpenAI API key | `sk-proj-...` |
| `SERPAPI_KEY` | ✅ Yes | SerpAPI key for Google search | `abc123...` |
| `CRUNCHBASE_RAPIDAPI_KEY` | ✅ Yes | RapidAPI key for Crunchbase | `xyz789...` |
| `CRUNCHBASE_RAPIDAPI_HOST` | ⚠️ Optional | Crunchbase API host | `crunchbase4.p.rapidapi.com` |

### Pipeline Configuration (pipeline.py)

```python
# Parallel processing workers (1-10)
MAX_WORKERS = 3  # Adjust based on system resources

# Date filtering (None = no limit)
date_limit = None  # Or specify days: 7, 30, etc.

# Skip stages
skip_scraping = False  # Set True to only parse existing URLs
skip_parsing = False   # Set True to only scrape new URLs
```

### AI Model Configuration

**Mistral AI** - `utils/ai_analysis.py`
```python
model = "ministral-3b-2512"
temperature = 0.1
max_tokens = 200
```

**OpenAI Agent** - `agents/Agent.py`
```python
model = "gpt-4o-mini"
tools = [serpapi_search, crunchbase_company]
timeout = 30.0  # seconds per API call
num_results = 10  # Google search results
```

### Scraper Configuration

**ANI Topics** - `scrapers/ANI.py`
```python
TOPICS = [
    "businesswire-india",
    "prnewswire",
    "globenewswire",
    "accesswire",
    "einnews",
    "businesswire-uk",
    "vmpl",
    "pr-urgent",
    "pr-newswire"
]
```

**PTI Configuration** - `scrapers/PTI.py`
```python
BASE_URL = "https://www.ptinews.com/presskeleases"
DATE_RANGE = 30  # days
```

**IANS Topics** - `scrapers/IANS.py`
```python
TOPICS = [
    "businesswire",
    "prnewswire",
    "vmpl"
]
```

### Logging Configuration (config/logger_config.py)

```python
# Log directory
LOG_DIR = "logs/"

# Log files (daily rotation)
pipeline_log = f"logs/pipeline_{date}.log"
ai_analysis_log = f"logs/ai_analysis_{date}.log"
errors_log = f"logs/errors_{date}.log"

# Log format
format = "%(asctime)s | %(levelname)s | %(message)s"
datefmt = "%H:%M:%S"

# Log levels
pipeline_logger = INFO
ai_logger = INFO
error_logger = ERROR
```

## 🐛 Troubleshooting

### Database Connection Issues

**Problem**: `ModuleNotFoundError: No module named 'psycopg2'`
```bash
# Solution: Install PostgreSQL driver
pip install psycopg2-binary
```

**Problem**: `psycopg2.OperationalError: could not connect to server`
```bash
# Check if PostgreSQL is running
sudo systemctl status postgresql

# Start PostgreSQL
sudo systemctl start postgresql

# Verify connection
psql -U myuser -d compititor_search
```

**Problem**: `FATAL: database "compititor_search" does not exist`
```bash
# Create database
sudo -u postgres psql
CREATE DATABASE compititor_search;
CREATE USER myuser WITH PASSWORD 'yourpassword';
GRANT ALL PRIVILEGES ON DATABASE compititor_search TO myuser;
```

### Import Errors After Restructuring

**Problem**: `ModuleNotFoundError: No module named 'db_config'`
```bash
# Solution: Update imports to use folder structure
from config.db_config import db  # ✅ Correct
from db_config import db  # ❌ Old structure
```

**Problem**: Files not found in new locations
```bash
# Verify folder structure
tree -L 2 -I 'env|__pycache__'

# Check __init__.py files exist
ls config/__init__.py scrapers/__init__.py utils/__init__.py agents/__init__.py
```

### AI API Issues

**Problem**: `MISTRAL_API_KEY missing` or `401 Unauthorized`
```bash
# Check .env file exists and has correct key
cat .env | grep MISTRAL_API_KEY

# Test Mistral AI connection
python -c "from utils.ai_analysis import CompanyNameAnalyzer; c = CompanyNameAnalyzer(); print('✅ OK')"
```

**Problem**: Agent not finding contacts - all "Not Available"
```bash
# Check API keys
cat .env | grep -E 'OPENAI|SERPAPI|CRUNCHBASE'

# Check SerpAPI credits
curl "https://serpapi.com/account?api_key=YOUR_KEY"

# Test agent manually
python agents/Agent.py
# Enter company name when prompted
```

**Problem**: `Agent timeout` or `httpx.ReadTimeout`
```python
# Solution: Increase timeout in agents/Agent.py
r = httpx.get(..., timeout=60.0)  # Increase from 30.0
```

### Scraping Issues

**Problem**: No articles found / Empty database
```bash
# Check internet connection
ping aninews.in

# Run scraper in non-headless mode for debugging
# Edit scrapers/ANI.py:
browser = p.chromium.launch(headless=False)  # Set False
```

**Problem**: `Playwright timeout` errors
```python
# Solution: Increase timeout in scraper files
page.goto(url, timeout=120000)  # 2 minutes
page.wait_for_selector("selector", timeout=60000)  # 1 minute
```

**Problem**: Content extraction fails - empty content
```bash
# Check article_parsing.py parsing logic
python utils/article_parsing.py

# Test specific URL
python -c "from utils.article_parsing import get_unparsed_articles, parse_article; parse_article('URL_HERE', None)"
```

### Performance Issues

**Problem**: Pipeline too slow
```bash
# Increase parallel workers (careful: more API calls)
python pipeline.py --workers 5

# Skip scraping if URLs already collected
python pipeline.py --skip-scraping

# Limit date range
python pipeline.py --date-limit 7
```

**Problem**: Agent taking too long per company (>60s)
```python
# Agent already optimized - no search limits
# Check logs for specific bottlenecks
tail -f logs/ai_analysis_$(date +%Y%m%d).log
```

**Problem**: Database queries slow
```sql
-- Check if indexes exist
SELECT indexname FROM pg_indexes WHERE tablename = 'articles';

-- Create missing indexes
CREATE INDEX idx_company_name ON articles(company_name);
CREATE INDEX idx_scraped_at ON articles(scraped_at);
```

### Log Analysis

```bash
# View today's pipeline logs
tail -f logs/pipeline_$(date +%Y%m%d).log

# Check for errors
grep ERROR logs/errors_$(date +%Y%m%d).log

# AI API call logs
tail -f logs/ai_analysis_$(date +%Y%m%d).log

# Count articles processed
grep "✅ Stored" logs/pipeline_$(date +%Y%m%d).log | wc -l
```

### Common Error Messages

| Error | Cause | Solution |
|-------|-------|----------|
| `relation "articles" does not exist` | Database not initialized | Run `python config/db_config.py` |
| `column "company_entities" does not exist` | Old schema | Run `python migrations/drop_json_columns.py` |
| `column "founders_info" does not exist` | Schema not migrated | Run `python migrations/update_founder_columns.py` |
| `No module named 'agno'` | Missing dependency | `pip install agno` |
| `playwright._impl._errors.Error: Browser closed` | Browser crashed | Restart pipeline, reduce workers |

## 📁 Project Structure

```
WebScraping/
│
├── pipeline.py                    # 🎯 Main orchestrator - runs entire pipeline
├── .env                          # 🔐 Environment variables (API keys, DB config)
├── README.md                     # 📖 This documentation
├── requirements.txt              # 📦 Python dependencies
│
├── config/                       # ⚙️ Configuration modules
│   ├── __init__.py
│   ├── db_config.py             # PostgreSQL connection & schema setup
│   └── logger_config.py         # Daily rotating logging configuration
│
├── scrapers/                     # 🌐 News source scrapers
│   ├── __init__.py
│   ├── ANI.py                   # Asian News International (9 topics)
│   ├── PTI.py                   # Press Trust of India
│   └── IANS.py                  # Indo-Asian News Service (3 topics)
│
├── utils/                        # 🛠️ Utility modules
│   ├── __init__.py
│   ├── article_parsing.py       # Dual parsing (Newspaper3k + BeautifulSoup)
│   └── ai_analysis.py           # Mistral AI company name extraction
│
├── agents/                       # 🤖 AI agents
│   ├── __init__.py
│   └── Agent.py                 # OpenAI GPT-4o agent for contact research
│
├── scripts/                      # 📜 Utility scripts
│   ├── __init__.py
│   ├── export_to_csv.py         # Export database to CSV
│   └── clear_database.py        # Clear all articles (with confirmation)
│
├── migrations/                   # 🔄 Database migrations
│   ├── __init__.py
│   ├── migrate_columns.py       # Add contact detail columns
│   ├── update_founder_columns.py # Split founder data into separate columns
│   ├── remove_json_columns.py   # Remove old JSON columns
│   └── drop_json_columns.py     # Drop JSON columns script
│
├── logs/                         # 📝 Auto-generated daily logs
│   ├── pipeline_YYYYMMDD.log    # Main pipeline execution
│   ├── ai_analysis_YYYYMMDD.log # AI API calls and responses
│   └── errors_YYYYMMDD.log      # Error tracking
│
└── env/                          # 🐍 Python virtual environment
    ├── bin/                      # Executables (python, pip, playwright)
    ├── lib/                      # Installed packages
    └── pyvenv.cfg
```

### Module Dependencies

```
pipeline.py
├── config.db_config          → PostgreSQL setup
├── config.logger_config      → Logging
├── scrapers.ANI             → ANI scraping
├── scrapers.PTI             → PTI scraping
├── scrapers.IANS            → IANS scraping
├── utils.article_parsing    → Content extraction
├── utils.ai_analysis        → Mistral AI extraction
└── agents.Agent             → Contact research

scrapers/*.py
└── config.db_config         → Database inserts

utils/article_parsing.py
└── config.db_config         → Update articles

utils/ai_analysis.py
└── config.logger_config     → AI logging

agents/Agent.py
├── agno                     → Agent framework
├── openai                   → GPT-4o model
└── httpx                    → API requests
```

## 📈 Performance Metrics & Benchmarks

### Processing Speed

| Stage | Avg Time | Notes |
|-------|----------|-------|
| ANI Scraping | 5-10 min | 9 topics, 5-10 pages each |
| PTI Scraping | 2-5 min | Single topic, date-filtered |
| IANS Scraping | 3-7 min | 3 topics, multiple pages |
| Article Parsing | 2-5s/article | Dual parsing fallback |
| AI Company Extraction | 0.5-1s/article | Mistral AI API |
| Agent Contact Research | 30-90s/company | Unlimited searches |
| **Total Pipeline** | **1-3 hours** | ~200-500 articles |

### API Usage & Costs

**Mistral AI** (Company Extraction)
- Model: `ministral-3b-2512`
- Input: ~4000 chars/article
- Cost: ~$0.0001/request
- Daily usage: ~500 calls = $0.05

**OpenAI** (Agent Research)
- Model: `gpt-4o-mini`
- Input: ~500 tokens/company
- Output: ~800 tokens/company
- Cost: ~$0.002/company
- Daily usage: ~100 companies = $0.20

**SerpAPI** (Google Search)
- Searches: 3-7 per company
- Cost: Included in monthly plan ($50/month for 5000 searches)
- Daily usage: ~400 searches

**Crunchbase API** (RapidAPI)
- Calls: 1 per company (if domain found)
- Cost: Included in monthly plan ($10/month for 500 calls)
- Daily usage: ~50 calls

**Total Daily Cost: ~$0.25 + API subscriptions**

### Database Statistics

```sql
-- Check database size
SELECT pg_size_pretty(pg_database_size('compititor_search'));

-- Table size
SELECT pg_size_pretty(pg_total_relation_size('articles'));

-- Row count
SELECT COUNT(*) FROM articles;

-- Contact discovery success rate
SELECT 
    COUNT(*) FILTER (WHERE company_name IS NOT NULL) as companies_found,
    COUNT(*) FILTER (WHERE communicator_name IS NOT NULL) as communicator_found,
    COUNT(*) FILTER (WHERE marketing_name IS NOT NULL) as marketing_found,
    COUNT(*) FILTER (WHERE founder_name IS NOT NULL) as founder_found
FROM articles;
```

### Optimization Tips

1. **Parallel Workers**: Increase from 3 to 5-7 (requires more RAM)
2. **Date Limiting**: Use `--date-limit 7` for recent articles only
3. **Skip Stages**: Use `--skip-scraping` or `--skip-parsing` for targeted runs
4. **Database Indexes**: Ensure all indexes are created (run `config/db_config.py`)
5. **SSD Storage**: Use SSD for PostgreSQL data directory
6. **Connection Pooling**: Consider pgBouncer for high-frequency queries

## 📊 Data Export & Analysis

### Export Formats

The pipeline supports two export formats for easy data analysis:

#### CSV Export
- **Filename**: `articles_export.csv`
- **Columns**: All 44 database columns
- **Best for**: Direct import to Excel, Google Sheets, data analysis tools
- **Size**: ~16 KB per 16 rows
- **Command**: `python scripts/export_to_csv.py`

#### Excel Export (Recommended)
- **Filename**: `articles_export.xlsx`
- **Sheets**: 4 different views
- **Best for**: Comprehensive analysis with multiple perspectives
- **Command**: `python scripts/export_to_excel.py`

### Excel Sheet Details

| Sheet | Purpose | Columns | Use Case |
|-------|---------|---------|----------|
| **Complete Data** | Full database snapshot | 44 | Complete backup, detailed analysis |
| **Contacts** | Contact information | 16 | Outreach campaigns, relationship management |
| **Company Info** | Organization details | 17 | Market research, investor analysis |
| **Articles** | Source articles | 9 | Press coverage tracking, content analysis |

### Column Reference

**Article Metadata (8 cols)**:
`id`, `publication_name`, `competitor`, `main_url`, `article_url`, `title`, `publish_date`, `content`

**Company Info (2 cols)**:
`company_name`, `company_website`

**Communicator (6 cols)**:
`communicator_name`, `communicator_designation`, `communicator_contact`, `communicator_email`, `communicator_linkedin`, `communicator_location`

**Marketing (6 cols)**:
`marketing_name`, `marketing_designation`, `marketing_contact`, `marketing_email`, `marketing_linkedin`, `marketing_location`

**Founder (5 cols)**:
`founder_name`, `founder_designation`, `founder_contact`, `founder_email`, `founder_linkedin`

**Other Contacts (1 col)**:
`other_contacts` (JSON array of additional team members)

**Organization (12 cols)**:
`org_industry`, `org_employee_headcount`, `org_annual_revenue`, `org_annual_revenue_printed`, `org_total_funding`, `org_founded_year`, `org_street_address`, `org_city`, `org_state`, `org_postal_code`, `org_country`, `org_location`, `org_description`, `org_linkedin_url`, `org_phone`

**Timestamp (1 col)**:
`scraped_at`

### Export Examples

```bash
# Basic export
python scripts/export_to_csv.py
python scripts/export_to_excel.py

# Custom filename
python scripts/export_to_csv.py sales_leads.csv
python scripts/export_to_excel.py market_research.xlsx

# Open in spreadsheet application
libreoffice articles_export.xlsx
open articles_export.csv
start articles_export.xlsx
```

### Data Quality Checks

After export, verify data completeness:

```python
import pandas as pd

df = pd.read_csv('articles_export.csv')

# Check coverage
print(f"Total records: {len(df)}")
print(f"Companies found: {df['company_name'].notna().sum()}")
print(f"Communicators: {df['communicator_name'].notna().sum()}")
print(f"Marketing: {df['marketing_name'].notna().sum()}")
print(f"Founders: {df['founder_name'].notna().sum()}")

# Check for email addresses
print(f"Communicator emails: {df['communicator_email'].notna().sum()}")
print(f"Marketing emails: {df['marketing_email'].notna().sum()}")

# Check for phone numbers
print(f"Communicator phones: {df['communicator_contact'].notna().sum()}")
print(f"Marketing phones: {df['marketing_contact'].notna().sum()}")

# Check for LinkedIn profiles
print(f"LinkedIn profiles: {df['communicator_linkedin'].notna().sum()}")
```

## 🔒 Security & Best Practices

### API Key Management

✅ **DO:**
- Store keys in `.env` file (git-ignored)
- Use environment variables
- Rotate keys regularly
- Use separate keys for dev/prod

❌ **DON'T:**
- Commit `.env` to git
- Hardcode keys in source files
- Share keys publicly
- Use production keys in development

### Database Security

```sql
-- Create read-only user for reporting
CREATE USER reporter WITH PASSWORD 'readonly123';
GRANT CONNECT ON DATABASE compititor_search TO reporter;
GRANT SELECT ON articles TO reporter;

-- Backup database daily
pg_dump -U myuser compititor_search > backup_$(date +%Y%m%d).sql

-- Restore from backup
psql -U myuser compititor_search < backup_20251204.sql
```

### Rate Limiting

- **SerpAPI**: 5000 searches/month (paid plan)
- **Crunchbase**: 500 calls/month (basic plan)
- **Mistral AI**: No hard limit (pay-as-you-go)
- **OpenAI**: Tier-based limits (check dashboard)

**Respect website rate limits:**
- Playwright waits for `networkidle`
- Implicit delays between requests
- Headless mode reduces load

## 📄 Data Privacy & Compliance

- **Public Data Only**: All scraped data is publicly available
- **No Personal Data**: No passwords, private profiles, or sensitive info
- **LinkedIn Profiles**: Only public profile URLs (no scraping LinkedIn directly)
- **Contact Information**: Only publicly listed business contacts
- **GDPR Compliance**: Data is for B2B research purposes

## 🚀 Deployment & Production

### Running as Background Service

```bash
# Using screen
screen -S pipeline
source env/bin/activate
python pipeline.py
# Press Ctrl+A then D to detach

# Reattach
screen -r pipeline
```

### Cron Job Setup

```bash
# Edit crontab
crontab -e

# Run daily at 2 AM
0 2 * * * cd /home/parth/Desktop/Learning/NR/WebScraping && source env/bin/activate && python pipeline.py >> logs/cron_$(date +\%Y\%m\%d).log 2>&1
```

### Systemd Service

```ini
# /etc/systemd/system/news-pipeline.service
[Unit]
Description=News Scraping Pipeline
After=network.target postgresql.service

[Service]
Type=simple
User=parth
WorkingDirectory=/home/parth/Desktop/Learning/NR/WebScraping
Environment="PATH=/home/parth/Desktop/Learning/NR/WebScraping/env/bin"
ExecStart=/home/parth/Desktop/Learning/NR/WebScraping/env/bin/python pipeline.py
Restart=on-failure
RestartSec=300

[Install]
WantedBy=multi-user.target
```

```bash
# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable news-pipeline
sudo systemctl start news-pipeline
sudo systemctl status news-pipeline
```

## 📚 Additional Resources

### API Documentation
- [Mistral AI Docs](https://docs.mistral.ai/)
- [OpenAI API Reference](https://platform.openai.com/docs/api-reference)
- [SerpAPI Documentation](https://serpapi.com/search-api)
- [Crunchbase API](https://data.crunchbase.com/docs)
- [Agno Framework](https://github.com/agno-framework/agno)

### Dependencies Documentation
- [Playwright Python](https://playwright.dev/python/)
- [Newspaper3k](https://newspaper.readthedocs.io/)
- [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/bs4/doc/)
- [psycopg2](https://www.psycopg.org/docs/)
- [PostgreSQL](https://www.postgresql.org/docs/)

## 📝 Changelog

### v2.0.0 - 2025-12-04
- ✅ Migrated from SQLite to PostgreSQL
- ✅ Added AI company extraction (Mistral AI)
- ✅ Integrated OpenAI agent for contact research
- ✅ Removed JSON storage, normalized to 27 flat columns
- ✅ Separated founder data into 5 individual columns
- ✅ Organized code into modular folder structure
- ✅ Added comprehensive logging system
- ✅ Removed agent search restrictions for thorough research
- ✅ Added CSV export functionality

### v1.0.0 - 2024-XX-XX
- Initial release with SQLite
- Basic scraping from ANI, PTI, IANS
- Simple article parsing

## 📧 Support & Contribution

For issues, questions, or contributions:
1. Check logs in `logs/` directory
2. Review this README thoroughly
3. Test with individual modules first
4. Verify environment variables in `.env`

---

**Last Updated**: December 4, 2025  
**Status**: Production Ready ✅  
**Version**: 2.0.0

---

## 🔗 GitHub Integration & Version Control

### Initial Git Setup

```bash
# Navigate to project directory
cd /home/parth/Desktop/Learning/NR/WebScraping

# Initialize git repository (if not already done)
git init

# Configure git (first time only)
git config --global user.name "Your Name"
git config --global user.email "your.email@example.com"
```

### Create .gitignore File

**CRITICAL**: Never commit sensitive data or large files to GitHub!

```bash
# Create .gitignore file
cat > .gitignore << 'EOF'
# Environment Variables (NEVER COMMIT)
.env

# Virtual Environment
env/
venv/
ENV/

# Python Cache
__pycache__/
*.py[cod]
*$py.class
*.so
.Python

# Logs
logs/
*.log

# Database Files (local development)
*.db
*.sqlite
*.sqlite3

# IDE Settings
.vscode/
.idea/
*.swp
*.swo
*~

# OS Files
.DS_Store
Thumbs.db

# Backup Files
*.bak
*.backup
backup_*.sql

# Jupyter Notebooks (if any)
.ipynb_checkpoints/

# Distribution / Packaging
build/
dist/
*.egg-info/
EOF
```

### Create GitHub Repository

**Option 1: Via GitHub Website**
1. Go to https://github.com/new
2. Repository name: `news-scraping-pipeline`
3. Description: `AI-powered news scraping with company intelligence`
4. Visibility: **Private** (recommended - contains API integrations)
5. DO NOT initialize with README (we already have one)
6. Click "Create repository"

**Option 2: Via GitHub CLI** (if installed)
```bash
gh repo create news-scraping-pipeline --private --source=. --remote=origin
```

### Initial Commit & Push

```bash
# Add all files (respects .gitignore)
git add .

# Create initial commit
git commit -m "Initial commit: News scraping pipeline v2.0.0

- PostgreSQL database integration
- AI company extraction (Mistral AI)
- Contact research agent (OpenAI GPT-4o)
- Normalized database schema (27 columns)
- Modular folder structure
- Comprehensive logging system"

# Add GitHub remote (replace YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/news-scraping-pipeline.git

# Push to GitHub
git branch -M main
git push -u origin main
```

### Daily Workflow

```bash
# Check status
git status

# Add modified files
git add .

# Commit changes
git commit -m "Description of changes"

# Push to GitHub
git push
```

### Common Git Commands

```bash
# View commit history
git log --oneline

# Check differences
git diff

# Undo uncommitted changes
git checkout -- filename.py

# Create new branch
git checkout -b feature/new-scraper

# Switch branches
git checkout main

# Merge branch
git merge feature/new-scraper

# Pull latest changes
git pull origin main

# View remotes
git remote -v
```

### Protecting Sensitive Data

**If you accidentally committed .env file:**

```bash
# Remove from git but keep local file
git rm --cached .env

# Commit the removal
git commit -m "Remove .env from version control"

# Force push to update remote
git push -f origin main

# IMPORTANT: Rotate all API keys immediately!
# - Generate new Mistral AI key
# - Generate new OpenAI key
# - Generate new SerpAPI key
# - Generate new Crunchbase key
```

**Add environment template:**

```bash
# Create .env.example (safe to commit)
cat > .env.example << 'EOF'
# PostgreSQL Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=compititor_search
DB_USER=your_db_user
DB_PASSWORD=your_db_password

# Mistral AI - Company Name Extraction
MISTRAL_API_KEY=your_mistral_api_key

# OpenAI - Agent Research
OPENAI_API_KEY=your_openai_api_key

# SerpAPI - Google Search
SERPAPI_KEY=your_serpapi_key

# Crunchbase API via RapidAPI
CRUNCHBASE_RAPIDAPI_KEY=your_rapidapi_key
CRUNCHBASE_RAPIDAPI_HOST=crunchbase4.p.rapidapi.com
EOF

# Add to git
git add .env.example
git commit -m "Add environment variables template"
git push
```

### Collaborating with Team

```bash
# Clone repository (team member)
git clone https://github.com/YOUR_USERNAME/news-scraping-pipeline.git
cd news-scraping-pipeline

# Create .env file (copy from password manager)
nano .env
# Paste environment variables

# Setup virtual environment
python3 -m venv env
source env/bin/activate
pip install -r requirements.txt
playwright install chromium

# Run database setup
python config/db_config.py

# Start working
git checkout -b feature/your-feature
```

### Creating requirements.txt

```bash
# Generate from current environment
pip freeze > requirements.txt

# Or manually create
cat > requirements.txt << 'EOF'
playwright==1.56.0
psycopg2-binary==2.9.9
python-dotenv==1.0.0
newspaper3k==0.2.8
beautifulsoup4==4.14.3
lxml==6.0.2
python-dateutil==2.9.0
mistralai==1.0.0
agno==0.1.0
openai==1.0.0
httpx==0.25.0
EOF

# Commit
git add requirements.txt
git commit -m "Add Python dependencies"
git push
```

### GitHub Repository Best Practices

✅ **DO:**
- Keep .env in .gitignore
- Commit requirements.txt
- Write descriptive commit messages
- Use branches for new features
- Add README with setup instructions
- Use private repository for proprietary code
- Add LICENSE file if open source

❌ **DON'T:**
- Commit .env or API keys
- Commit env/ folder
- Commit logs/ or database files
- Push directly to main without testing
- Commit large binary files
- Force push to shared branches

### Useful GitHub Features

**1. GitHub Actions (CI/CD)**
Create `.github/workflows/test.yml`:
```yaml
name: Test Pipeline
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.10'
      - run: pip install -r requirements.txt
      - run: python -m pytest tests/
```

**2. Repository Secrets**
Store API keys in GitHub Secrets:
- Settings → Secrets → New repository secret
- Use in Actions: `${{ secrets.MISTRAL_API_KEY }}`

**3. Releases**
Create releases for major versions:
```bash
git tag -a v2.0.0 -m "Version 2.0.0 - PostgreSQL + AI Integration"
git push origin v2.0.0
```

### Clone & Setup Guide (for new developers)

```bash
# 1. Clone repository
git clone https://github.com/YOUR_USERNAME/news-scraping-pipeline.git
cd news-scraping-pipeline

# 2. Create virtual environment
python3 -m venv env
source env/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
playwright install chromium

# 4. Setup environment variables
cp .env.example .env
nano .env  # Add your API keys

# 5. Setup PostgreSQL database
sudo -u postgres psql
CREATE DATABASE compititor_search;
CREATE USER myuser WITH PASSWORD 'yourpassword';
GRANT ALL PRIVILEGES ON DATABASE compititor_search TO myuser;
\q

# 6. Initialize database schema
python config/db_config.py

# 7. Test pipeline
python pipeline.py --help

# 8. Start developing
git checkout -b feature/your-name
```

---

**Repository URL**: `https://github.com/YOUR_USERNAME/news-scraping-pipeline`  
**Documentation**: See README.md  
**Issues**: Use GitHub Issues for bug reports
