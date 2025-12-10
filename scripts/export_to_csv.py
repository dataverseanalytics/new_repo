#!/usr/bin/env python3
"""
Export PostgreSQL data to CSV file with flat columns.
"""
import csv
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.db_config import DatabaseConfig

def export_to_csv(output_file="articles_export.csv"):
    """Export all articles with contact details to CSV."""
    
    print(f"📊 Exporting data to {output_file}...")
    
    try:
        db = DatabaseConfig()
        conn = db.get_connection()
        cursor = conn.cursor()
    except Exception as e:
        print(f"❌ Database connection error: {e}")
        print("⚠️ Make sure PostgreSQL is running and .env has correct credentials")
        return
    
    # Select all relevant columns (including all address fields and content)
    cursor.execute("""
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
    """)
    
    rows = cursor.fetchall()
    
    if not rows:
        print("❌ No data found with company information")
        cursor.close()
        conn.close()
        return
    
    # Column headers (matching database columns)
    headers = [
        "ID",
        "Publication",
        "Competitor",
        "Main URL",
        "Article URL",
        "Title",
        "Publish Date",
        "Content",
        "Company Name",
        "Company Website",
        "Communicator Name",
        "Communicator Designation",
        "Communicator Contact",
        "Communicator Email",
        "Communicator LinkedIn",
        "Communicator Location",
        "Marketing Name",
        "Marketing Designation",
        "Marketing Contact",
        "Marketing Email",
        "Marketing LinkedIn",
        "Marketing Location",
        "Founder Name",
        "Founder Designation",
        "Founder Contact",
        "Founder Email",
        "Founder LinkedIn",
        "Other Contacts",
        "Organization Industry",
        "Organization Employee Headcount",
        "Organization Annual Revenue",
        "Organization Annual Revenue (Printed)",
        "Organization Total Funding",
        "Organization Founded Year",
        "Organization Street Address",
        "Organization City",
        "Organization State",
        "Organization Postal Code",
        "Organization Country",
        "Organization Location",
        "Organization Description",
        "Organization LinkedIn URL",
        "Organization Phone",
        "Scraped At"
    ]
    
    # Write to CSV
    with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(headers)
        
        for row in rows:
            writer.writerow(row)
    
    cursor.close()
    conn.close()
    
    print(f"✅ Exported {len(rows)} rows to {output_file}")
    print(f"\nColumns exported:")
    for i, header in enumerate(headers, 1):
        print(f"  {i}. {header}")


if __name__ == "__main__":
    output_file = sys.argv[1] if len(sys.argv) > 1 else "articles_export.csv"
    export_to_csv(output_file)
