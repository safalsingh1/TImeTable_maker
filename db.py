"""
Database module for Timetable Management System
Handles SQLite database initialization and CRUD operations
"""

import sqlite3
import pandas as pd
from typing import Optional, Dict, List, Tuple

DB_PATH = "instance/timetable.db"


def get_connection():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Return rows as dictionaries
    return conn


def init_db():
    """Initialize database with required tables"""
    import os
    os.makedirs("instance", exist_ok=True)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('ADMIN', 'INCHARGE')),
            department TEXT
        )
    """)
    
    # Create timetable table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            department TEXT NOT NULL,
            course TEXT NOT NULL,
            semester TEXT NOT NULL,
            section TEXT NOT NULL,
            day TEXT NOT NULL,
            time_slot TEXT NOT NULL,
            subject_code TEXT,
            subject_name TEXT,
            faculty_name TEXT,
            room TEXT
        )
    """)
    
    # Create faculty table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS faculty (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            faculty_name TEXT NOT NULL,
            department TEXT NOT NULL,
            max_lectures_per_day INTEGER DEFAULT 6,
            UNIQUE(faculty_name, department)
        )
    """)
    
    conn.commit()
    conn.close()
    
    # Create default users if not exist
    create_default_users()


def create_default_users():
    """Insert default test users into the database"""
    conn = get_connection()
    cursor = conn.cursor()
    
    default_users = [
        ("admin", "admin123", "ADMIN", None),
        ("cse_incharge", "cse123", "INCHARGE", "CSE"),
        ("ece_incharge", "ece123", "INCHARGE", "ECE"),
        ("eee_incharge", "eee123", "INCHARGE", "EEE"),
        ("mech_incharge", "mech123", "INCHARGE", "MECH"),
    ]
    
    for username, password, role, department in default_users:
        try:
            cursor.execute(
                "INSERT INTO users (username, password, role, department) VALUES (?, ?, ?, ?)",
                (username, password, role, department)
            )
        except sqlite3.IntegrityError:
            # User already exists, skip
            pass
    
    conn.commit()
    conn.close()


def get_user(username: str, password: str) -> Optional[Dict]:
    """
    Authenticate user and return user record
    Returns None if authentication fails
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        "SELECT id, username, role, department FROM users WHERE username = ? AND password = ?",
        (username, password)
    )
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None


def delete_all_timetable():
    """Clear timetable and faculty tables before new upload"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM timetable")
    cursor.execute("DELETE FROM faculty")
    
    conn.commit()
    conn.close()


def load_timetable_to_db(df: pd.DataFrame):
    """
    Bulk insert timetable data from DataFrame
    Expected columns: Department, Course, Semester, Section, Day, Time, 
                      Subject Code, Subject Name, Faculty Name, Room
    """
    conn = get_connection()
    
    # Rename columns to match database schema
    df_clean = df.copy()
    column_mapping = {
        'Department': 'department',
        'Course': 'course',
        'Semester': 'semester',
        'Section': 'section',
        'Day': 'day',
        'Time Slot': 'time_slot',
        'Subject Code': 'subject_code',
        'Subject Name': 'subject_name',
        'Faculty Name': 'faculty_name',
        'Room/Lab': 'room'  # Note: Excel has 'Room/Lab'
    }
    
    df_clean = df_clean.rename(columns=column_mapping)
    
    # Select only required columns
    required_cols = ['department', 'course', 'semester', 'section', 'day', 
                     'time_slot', 'subject_code', 'subject_name', 'faculty_name', 'room']
    df_clean = df_clean[required_cols]
    
    # Insert into database
    df_clean.to_sql('timetable', conn, if_exists='append', index=False)
    
    conn.close()


def load_faculty_to_db(df: pd.DataFrame):
    """
    Bulk insert faculty data from DataFrame
    Expected columns: faculty_name, department, max_lectures_per_day
    """
    conn = get_connection()
    
    # Insert into database, ignore duplicates
    for _, row in df.iterrows():
        try:
            conn.execute(
                "INSERT OR IGNORE INTO faculty (faculty_name, department, max_lectures_per_day) VALUES (?, ?, ?)",
                (row['faculty_name'], row['department'], row.get('max_lectures_per_day', 6))
            )
        except Exception:
            pass
    
    conn.commit()
    conn.close()


def get_timetable(department_filter: Optional[str] = None) -> pd.DataFrame:
    """
    Fetch timetable rows, optionally filtered by department
    Returns DataFrame with all timetable columns
    """
    conn = get_connection()
    
    if department_filter:
        query = "SELECT * FROM timetable WHERE department = ? ORDER BY day, time_slot"
        df = pd.read_sql_query(query, conn, params=(department_filter,))
    else:
        query = "SELECT * FROM timetable ORDER BY department, day, time_slot"
        df = pd.read_sql_query(query, conn)
    
    conn.close()
    return df


def update_timetable_row(row_id: int, updates: Dict):
    """
    Update a single timetable entry
    updates: dict with column names as keys and new values as values
    """
    conn = get_connection()
    cursor = conn.cursor()
    
    # Build UPDATE query dynamically
    set_clause = ", ".join([f"{key} = ?" for key in updates.keys()])
    values = list(updates.values()) + [row_id]
    
    query = f"UPDATE timetable SET {set_clause} WHERE id = ?"
    cursor.execute(query, values)
    
    conn.commit()
    conn.close()


def get_timetable_row(row_id: int) -> Optional[Dict]:
    """Get a single timetable row by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM timetable WHERE id = ?", (row_id,))
    row = cursor.fetchone()
    conn.close()
    
    if row:
        return dict(row)
    return None
