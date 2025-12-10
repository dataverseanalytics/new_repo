#!/usr/bin/env python3
"""
Clear all data from articles table in PostgreSQL database.
"""
from config.db_config import db

def clear_all_data():
    """Delete all rows from articles table."""
    
    print("⚠️  WARNING: This will delete ALL data from the articles table!")
    confirm = input("Type 'YES' to confirm deletion: ").strip()
    
    if confirm != "YES":
        print("❌ Operation cancelled")
        return
    
    print("\n🗑️  Deleting all data...")
    
    conn = db.get_connection()
    cursor = conn.cursor()
    
    # Get count before deletion
    cursor.execute("SELECT COUNT(*) FROM articles")
    count_before = cursor.fetchone()[0]
    
    print(f"Found {count_before} articles in database")
    
    if count_before == 0:
        print("✅ Database is already empty")
        cursor.close()
        conn.close()
        return
    
    # Delete all rows
    cursor.execute("DELETE FROM articles")
    conn.commit()
    
    # Verify deletion
    cursor.execute("SELECT COUNT(*) FROM articles")
    count_after = cursor.fetchone()[0]
    
    cursor.close()
    conn.close()
    
    print(f"✅ Deleted {count_before} articles")
    print(f"Remaining articles: {count_after}")
    print("\n✅ Database cleared successfully!")


if __name__ == "__main__":
    clear_all_data()
