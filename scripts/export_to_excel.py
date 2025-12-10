#!/usr/bin/env python3
"""
Export PostgreSQL data to Excel file with multiple sheets.
"""
import sys
import os
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from config.db_config import DatabaseConfig

def export_to_excel(output_file="articles_export.xlsx"):
    """Export all articles with contact details to Excel with multiple sheets."""
    
    print(f"📊 Exporting data to {output_file}...")
    
    try:
        db = DatabaseConfig()
        conn = db.get_connection()
    except Exception as e:
        print(f"❌ Database connection error: {e}")
        print("⚠️ Make sure PostgreSQL is running and .env has correct credentials")
        return

    try:
        # Query 1: Complete data with all columns
        print("  📋 Fetching complete company data...")
        query_complete = """
            SELECT 
                id,
                publication_name,
                competitor,
                main_url,
                article_url,
                title,
                publish_date,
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
                other_contacts,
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
                scraped_at
            FROM articles
            WHERE company_name IS NOT NULL
            ORDER BY scraped_at DESC
        """
        
        df_complete = pd.read_sql(query_complete, conn)
        
        if df_complete.empty:
            print("❌ No data found with company information")
            conn.close()
            return
        
        print(f"  ✅ Loaded {len(df_complete)} complete records")
        
        # Query 2: Contact summary
        print("  📞 Fetching contact summary...")
        query_contacts = """
            SELECT 
                company_name,
                company_website,
                org_linkedin_url,
                communicator_name,
                communicator_email,
                communicator_contact,
                communicator_designation,
                marketing_name,
                marketing_email,
                marketing_contact,
                marketing_designation,
                founder_name,
                founder_email,
                founder_contact,
                org_phone,
                other_contacts
            FROM articles
            WHERE company_name IS NOT NULL
            ORDER BY scraped_at DESC
        """
        
        df_contacts = pd.read_sql(query_contacts, conn)
        print(f"  ✅ Loaded {len(df_contacts)} contact records")
        
        # Query 3: Company info
        print("  🏢 Fetching company information...")
        query_company = """
            SELECT DISTINCT
                company_name,
                company_website,
                org_linkedin_url,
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
                org_phone,
                org_description
            FROM articles
            WHERE company_name IS NOT NULL
            ORDER BY company_name
        """
        
        df_company = pd.read_sql(query_company, conn)
        print(f"  ✅ Loaded {len(df_company)} company records")
        
        # Query 4: Articles summary
        print("  📰 Fetching articles summary...")
        query_articles = """
            SELECT 
                publication_name,
                competitor,
                main_url,
                article_url,
                title,
                publish_date,
                company_name,
                content,
                scraped_at
            FROM articles
            WHERE company_name IS NOT NULL
            ORDER BY publish_date DESC
        """
        
        df_articles = pd.read_sql(query_articles, conn)
        print(f"  ✅ Loaded {len(df_articles)} article records")
        
        conn.close()
        
        # Write to Excel with multiple sheets
        print(f"\n  📝 Writing to Excel file...")
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            # Sheet 1: Complete Data
            df_complete.to_excel(writer, sheet_name='Complete Data', index=False)
            print(f"    ✅ Complete Data sheet ({len(df_complete)} rows)")
            
            # Sheet 2: Contacts Summary
            df_contacts.to_excel(writer, sheet_name='Contacts', index=False)
            print(f"    ✅ Contacts sheet ({len(df_contacts)} rows)")
            
            # Sheet 3: Company Info
            df_company.to_excel(writer, sheet_name='Company Info', index=False)
            print(f"    ✅ Company Info sheet ({len(df_company)} rows)")
            
            # Sheet 4: Articles
            df_articles.to_excel(writer, sheet_name='Articles', index=False)
            print(f"    ✅ Articles sheet ({len(df_articles)} rows)")
        
        print(f"\n✅ Successfully exported to {output_file}")
        print(f"   Size: {os.path.getsize(output_file) / 1024:.1f} KB")
        print(f"\n📊 Summary:")
        print(f"   • Complete Data: {len(df_complete)} rows, {len(df_complete.columns)} columns")
        print(f"   • Contacts: {len(df_contacts)} rows")
        print(f"   • Company Info: {len(df_company)} rows")
        print(f"   • Articles: {len(df_articles)} rows")
        
    except Exception as e:
        print(f"❌ Export error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        try:
            conn.close()
        except:
            pass


if __name__ == "__main__":
    output_file = sys.argv[1] if len(sys.argv) > 1 else "articles_export.xlsx"
    export_to_excel(output_file)
