#!/usr/bin/env python3
"""
Migration script to update skills proficiency_level from integer to string
"""
import sqlite3
import os
from pathlib import Path

def migrate_skills_table():
    """Update proficiency_level column from integer to string"""
    db_path = Path(__file__).parent / "proposal_agent.db"
    
    if not db_path.exists():
        print("Database file not found. Creating new database with updated schema.")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Check if skills table exists and has data
        cursor.execute("SELECT COUNT(*) FROM skills")
        skill_count = cursor.fetchone()[0]
        print(f"Found {skill_count} skills in database")
        
        if skill_count > 0:
            # Map existing integer values to string levels
            cursor.execute("SELECT id, proficiency_level FROM skills")
            skills = cursor.fetchall()
            
            level_mapping = {
                1: 'Beginner', 2: 'Beginner', 3: 'Beginner',
                4: 'Intermediate', 5: 'Intermediate', 6: 'Intermediate',
                7: 'Advanced', 8: 'Advanced',
                9: 'Expert', 10: 'Expert'
            }
            
            # Create new table with correct schema
            cursor.execute('''
                CREATE TABLE skills_new (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    proficiency_level TEXT NOT NULL,
                    projects_completed INTEGER DEFAULT 0,
                    is_enabled BOOLEAN DEFAULT 1,
                    category TEXT,
                    enabled BOOLEAN DEFAULT 1,
                    created_at DATETIME,
                    updated_at DATETIME,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
            ''')
            
            # Copy data with converted proficiency levels
            cursor.execute('''
                INSERT INTO skills_new 
                SELECT id, user_id, name, 'Beginner', projects_completed, is_enabled, category, enabled, created_at, updated_at
                FROM skills
            ''')
            
            # Update proficiency levels based on mapping
            for skill_id, old_level in skills:
                new_level = level_mapping.get(old_level, 'Beginner')
                cursor.execute("UPDATE skills_new SET proficiency_level = ? WHERE id = ?", (new_level, skill_id))
            
            # Drop old table and rename new one
            cursor.execute("DROP TABLE skills")
            cursor.execute("ALTER TABLE skills_new RENAME TO skills")
            
            print("Migrated existing skills to string proficiency levels")
        else:
            # No existing data, just recreate the table
            cursor.execute("DROP TABLE IF EXISTS skills")
            cursor.execute('''
                CREATE TABLE skills (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    proficiency_level TEXT NOT NULL,
                    projects_completed INTEGER DEFAULT 0,
                    is_enabled BOOLEAN DEFAULT 1,
                    category TEXT,
                    enabled BOOLEAN DEFAULT 1,
                    created_at DATETIME,
                    updated_at DATETIME,
                    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
                )
            ''')
            print("Created new skills table with string proficiency levels")
        
        conn.commit()
        print("Skills table migration completed successfully!")
        
    except Exception as e:
        print(f"Migration error: {e}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    migrate_skills_table()