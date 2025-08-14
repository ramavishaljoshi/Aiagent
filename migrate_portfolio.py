#!/usr/bin/env python3
"""
Migration script to add new portfolio fields
"""
import sqlite3
import os
from pathlib import Path

def migrate_portfolio_table():
    """Add new columns to portfolio_items table"""
    db_path = Path(__file__).parent / "proposal_agent.db"
    
    if not db_path.exists():
        print("Database file not found. Creating new database with updated schema.")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if new columns already exist
        cursor.execute("PRAGMA table_info(portfolio_items)")
        columns = [row[1] for row in cursor.fetchall()]
        
        new_columns = {
            'project_url': 'TEXT',
            'github_url': 'TEXT',
            'image_url': 'TEXT',
            'status': 'TEXT DEFAULT "Completed"'
        }
        
        for column_name, column_type in new_columns.items():
            if column_name not in columns:
                print(f"Adding column {column_name}...")
                cursor.execute(f"ALTER TABLE portfolio_items ADD COLUMN {column_name} {column_type}")
        
        # Copy live_url to project_url for existing records
        cursor.execute("UPDATE portfolio_items SET project_url = live_url WHERE project_url IS NULL AND live_url IS NOT NULL")
        
        # Make results optional by allowing NULL
        print("Making results column optional...")
        # SQLite doesn't support ALTER COLUMN, so we need to recreate the table
        # First, backup existing data
        cursor.execute("CREATE TABLE portfolio_items_backup AS SELECT * FROM portfolio_items")
        
        # Drop the original table
        cursor.execute("DROP TABLE portfolio_items")
        
        # Recreate table with results as nullable
        cursor.execute('''
            CREATE TABLE portfolio_items (
                id VARCHAR NOT NULL, 
                user_id VARCHAR NOT NULL, 
                title VARCHAR(255) NOT NULL, 
                description TEXT NOT NULL, 
                technologies JSON, 
                results TEXT, 
                duration VARCHAR(50), 
                budget_range VARCHAR(50), 
                client_name VARCHAR(255), 
                client_rating INTEGER, 
                testimonial TEXT, 
                live_url VARCHAR(500), 
                media_urls JSON, 
                is_featured BOOLEAN, 
                link VARCHAR, 
                created_at DATETIME, 
                updated_at DATETIME, 
                project_url TEXT, 
                github_url TEXT, 
                image_url TEXT, 
                status TEXT DEFAULT "Completed", 
                PRIMARY KEY (id), 
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
            )
        ''')
        
        # Create index
        cursor.execute("CREATE INDEX ix_portfolio_items_id ON portfolio_items (id)")
        
        # Restore data
        cursor.execute('''
            INSERT INTO portfolio_items 
            SELECT * FROM portfolio_items_backup
        ''')
        
        # Drop backup table
        cursor.execute("DROP TABLE portfolio_items_backup")
        
        conn.commit()
        print("Portfolio table migration completed successfully!")
        
    except Exception as e:
        print(f"Migration error: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate_portfolio_table()