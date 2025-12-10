"""
PostgreSQL database configuration and connection management.
"""
import os
import psycopg2
import psycopg2.extras
from contextlib import contextmanager
from config.logger_config import pipeline_logger

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Database configuration from environment variables
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "news_scraping")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")


class DatabaseConfig:
    """PostgreSQL database configuration and connection management."""
    
    def __init__(self):
        self.connection_params = {
            'host': DB_HOST,
            'port': DB_PORT,
            'dbname': DB_NAME,
            'user': DB_USER,
            'password': DB_PASSWORD
        }
        pipeline_logger.info(f"PostgreSQL connection: {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}")
    
    def get_connection(self):
        """Get a PostgreSQL database connection."""
        return psycopg2.connect(**self.connection_params)
    
    @contextmanager
    def get_cursor(self, commit=True):
        """Context manager for database cursor with auto-commit."""
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            yield cursor
            if commit:
                conn.commit()
        except Exception as e:
            conn.rollback()
            pipeline_logger.error(f"Database error: {e}")
            raise
        finally:
            cursor.close()
            conn.close()
    
    def execute_query(self, query, params=None, fetch=False, commit=True):
        """Execute a query with parameters."""
        with self.get_cursor(commit=commit) as cursor:
            cursor.execute(query, params or ())
            if fetch:
                return cursor.fetchall()
            return cursor.rowcount


# Global database instance
db = DatabaseConfig()


def setup_database():
    """Create database tables if they don't exist."""
    pipeline_logger.info("Setting up PostgreSQL database schema...")
    
    # Try to create database if it doesn't exist
    try:
        temp_conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname='postgres',
            user=DB_USER,
            password=DB_PASSWORD
        )
        temp_conn.autocommit = True
        temp_cursor = temp_conn.cursor()
        
        # Check if our database exists
        temp_cursor.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (DB_NAME,)
        )
        
        if not temp_cursor.fetchone():
            temp_cursor.execute(f"CREATE DATABASE {DB_NAME}")
            pipeline_logger.info(f"Created PostgreSQL database: {DB_NAME}")
        
        temp_cursor.close()
        temp_conn.close()
    except Exception as e:
        pipeline_logger.warning(f"Could not create database (may already exist): {e}")
    
    # Create tables
    create_table_query = """
    CREATE TABLE IF NOT EXISTS articles (
        id SERIAL PRIMARY KEY,
        publication_name VARCHAR(100),
        competitor VARCHAR(200),
        main_url TEXT,
        article_url TEXT UNIQUE,
        title TEXT,
        publish_date TIMESTAMP,
        content TEXT,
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
        org_phone VARCHAR(50),
        scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """
    
    # Create indexes
    index_queries = [
        "CREATE INDEX IF NOT EXISTS idx_article_url ON articles(article_url)",
        "CREATE INDEX IF NOT EXISTS idx_publication_name ON articles(publication_name)",
        "CREATE INDEX IF NOT EXISTS idx_publish_date ON articles(publish_date)",
        "CREATE INDEX IF NOT EXISTS idx_company_name ON articles(company_name)"
    ]
    
    with db.get_cursor() as cursor:
        cursor.execute(create_table_query)
        for index_query in index_queries:
            try:
                cursor.execute(index_query)
            except Exception as e:
                pipeline_logger.warning(f"Index creation warning: {e}")
    
    pipeline_logger.info("✅ PostgreSQL database schema setup complete")


def get_connection():
    """Get a database connection."""
    return db.get_connection()


if __name__ == "__main__":
    # Test database connection
    print("Testing PostgreSQL connection...")
    
    try:
        conn = db.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT version()")
        print(f"PostgreSQL version: {cursor.fetchone()[0]}")
        cursor.close()
        conn.close()
        print("✅ Connection successful!")
        
        # Setup schema
        setup_database()
        print("✅ Schema setup complete!")
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
