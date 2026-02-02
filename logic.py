"""
Business logic module for Timetable Management System
Handles validation, conflict detection, and authorization
"""

import pandas as pd
import openpyxl
from typing import Tuple, Optional
import db
from xhtml2pdf import pisa
import io


def validate_excel_structure(file) -> Tuple[bool, str]:
    """
    Validate uploaded Excel file structure
    Returns: (is_valid: bool, error_message: str)
    """
    try:
        # Load workbook
        wb = openpyxl.load_workbook(file)
        
        # Get first sheet (assuming timetable data is in first sheet)
        if len(wb.sheetnames) == 0:
            return False, "Excel file has no sheets"
        
        sheet = wb[wb.sheetnames[0]]
        
        # Get header row
        headers = [str(cell.value).strip() for cell in sheet[1] if cell.value]
        
        # Required columns (matching actual Excel file)
        required_columns = [
            'Department', 'Course', 'Semester', 'Section', 'Day', 'Time Slot',
            'Subject Code', 'Subject Name', 'Faculty Name', 'Room/Lab'
        ]
        
        # Check if all required columns exist
        missing_columns = []
        for col in required_columns:
            if col not in headers:
                missing_columns.append(col)
        
        if missing_columns:
            print(f"DEBUG: Headers found: {headers}")
            print(f"DEBUG: Missing: {missing_columns}")
            return False, f"Missing required columns: {', '.join(missing_columns)}"
        
        return True, "Valid Excel structure"
    
    except Exception as e:
        return False, f"Error reading Excel file: {str(e)}"


def parse_excel_to_dataframes(file) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load Excel and return timetable and faculty DataFrames
    Returns: (timetable_df, faculty_df)
    """
    # Read the first sheet as timetable data
    df = pd.read_excel(file, sheet_name=0)
    
    # Clean up column names (strip whitespace)
    df.columns = df.columns.str.strip()
    
    # Timetable dataframe
    timetable_df = df.copy()
    
    # Derive faculty dataframe from timetable
    # Get unique (Faculty Name, Department) combinations
    faculty_df = df[['Faculty Name', 'Department']].drop_duplicates()
    faculty_df = faculty_df.rename(columns={'Faculty Name': 'faculty_name', 'Department': 'department'})
    faculty_df['max_lectures_per_day'] = 6  # Default value
    
    return timetable_df, faculty_df


def check_faculty_conflict(faculty_name: str, day: str, time_slot: str, exclude_row_id: Optional[int] = None) -> bool:
    """
    Check if faculty has a scheduling conflict
    Returns True if conflict exists (same faculty, same day/time, different row)
    """
    conn = db.get_connection()
    cursor = conn.cursor()
    
    if exclude_row_id:
        query = """
            SELECT COUNT(*) as count FROM timetable 
            WHERE faculty_name = ? AND day = ? AND time_slot = ? AND id != ?
        """
        cursor.execute(query, (faculty_name, day, time_slot, exclude_row_id))
    else:
        query = """
            SELECT COUNT(*) as count FROM timetable 
            WHERE faculty_name = ? AND day = ? AND time_slot = ?
        """
        cursor.execute(query, (faculty_name, day, time_slot))
    
    result = cursor.fetchone()
    conn.close()
    
    return result['count'] > 0


def can_user_edit_row(user_role: str, user_dept: Optional[str], row_dept: str) -> Tuple[bool, str]:
    """
    Check if user can edit a timetable row
    Returns: (allowed: bool, reason: str)
    """
    if user_role == "ADMIN":
        return True, "Admin can edit all departments"
    
    if user_role == "INCHARGE":
        if user_dept == row_dept:
            return True, f"In-charge can edit their department ({user_dept})"
        else:
            return False, f"You can only edit {user_dept} department rows, not {row_dept}"
    
    return False, "Invalid user role"





def get_faculty_schedule(faculty_name: str, day: str) -> pd.DataFrame:
    """
    Get all classes for a faculty member on a specific day
    Useful for displaying conflict information
    """
    conn = db.get_connection()
    query = """
        SELECT * FROM timetable 
        WHERE faculty_name = ? AND day = ?
        ORDER BY time_slot
    """
    df = pd.read_sql_query(query, conn, params=(faculty_name, day))
    conn.close()
    
    return df


def _parse_time_for_sort(time_str: str):
    """
    Helper to parse time slot string for sorting
    Handles "9:00 AM", "9:00 AM - 10:00 AM" etc.
    Returns: Comparable value (minutes from midnight)
    """
    try:
        # Extract first part if range
        start_time = time_str.split('-')[0].strip()
        
        # Parse AM/PM
        is_pm = 'PM' in start_time.upper()
        time_parts = start_time.upper().replace('AM', '').replace('PM', '').strip().split(':')
        
        hour = int(time_parts[0])
        minute = int(time_parts[1]) if len(time_parts) > 1 else 0
        
        # Adjust 12 PM/AM
        if is_pm and hour != 12:
            hour += 12
        if not is_pm and hour == 12:
            hour = 0
            
        return hour * 60 + minute
    except:
        return 9999  # Put invalid times at end


def generate_matrix_view(df: pd.DataFrame) -> pd.DataFrame:
    """
    Transform flat timetable dataframe into a matrix/grid view
    Rows: Day, Section
    Columns: Time Slots
    Cells: Subject\nFaculty\nRoom
    """
    if df.empty:
        return pd.DataFrame()
    
    # Create copy to avoid modifying original
    matrix_data = df.copy()
    
    # Create cell content
    def format_cell(row):
        parts = []
        if row['subject_code']: parts.append(str(row['subject_code']))
        if row['subject_name']: parts.append(str(row['subject_name']))
        if row['faculty_name']: parts.append(str(row['faculty_name']))
        if row['room']: parts.append(str(row['room']))
        return "\n".join(parts)
        
    matrix_data['cell_content'] = matrix_data.apply(format_cell, axis=1)
    
    # Pivot
    # Use aggregation 'first' (conflict detection should prevent multiples, but safety first)
    pivot_df = matrix_data.pivot_table(
        index=['day', 'section'],
        columns='time_slot',
        values='cell_content',
        aggfunc='first'
    )
    
    # 1. Sort Days
    day_order = {
        'Monday': 1, 'Tuesday': 2, 'Wednesday': 3, 
        'Thursday': 4, 'Friday': 5, 'Saturday': 6, 'Sunday': 7
    }
    
    # Sort index by day then section
    pivot_df = pivot_df.reset_index()
    pivot_df['day_rank'] = pivot_df['day'].map(day_order).fillna(99)
    pivot_df = pivot_df.sort_values(['day_rank', 'section'])
    
    # Clean up index
    pivot_df = pivot_df.set_index(['day', 'section'])
    pivot_df = pivot_df.drop('day_rank', axis=1)
    
    # 2. Sort Time Columns
    time_cols = pivot_df.columns.tolist()
    time_cols.sort(key=_parse_time_for_sort)
    pivot_df = pivot_df[time_cols]
    
    return pivot_df


def generate_html_timetable(df: pd.DataFrame, department: str = "", course: str = "", semester: str = "", room: str = "") -> str:
    """
    Generate a styled HTML timetable matching the printed format
    """
    if df.empty:
        return "<p>No data available</p>"
        
    # Get unique days and sections to structure the table
    days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    existing_days = [d for d in days_order if d in df['day'].unique()]
    sections = sorted(df['section'].unique().tolist())
    
    # Get unique time slots and sort them
    time_slots = df['time_slot'].unique().tolist()
    time_slots.sort(key=_parse_time_for_sort)
    
    # Create the matrix for lookup
    # key: (day, section, time_slot) -> content
    schedule_map = {}
    for _, row in df.iterrows():
        key = (row['day'], row['section'], row['time_slot'])
        
        # Format content
        content_parts = []
        if pd.notna(row['subject_code']): content_parts.append(str(row['subject_code']))
        if pd.notna(row['subject_name']): content_parts.append(f"<b>{row['subject_name']}</b>")
        if pd.notna(row['faculty_name']): content_parts.append(f"({str(row['faculty_name'])})")
        if pd.notna(row['room']): content_parts.append(str(row['room']))
        
        schedule_map[key] = "<br>".join(content_parts)

    # CSS Styles
    style = """
    <style>
        @page {
            size: a3 landscape;
            margin: 1cm;
        }
        .timetable-container {
            font-family: Arial, sans-serif;
            margin: 0px;
            background-color: white;
            padding: 10px;
        }
        .timetable-header {
            text-align: center;
            margin-bottom: 20px;
            text-transform: uppercase;
            font-weight: bold;
            font-size: 14px;
        }
        .meta-info {
            margin-bottom: 15px;
            font-weight: bold;
            font-size: 12px;
        }
        table.timetable {
            width: 100%;
            border-collapse: collapse;
            border: 1px solid black;
            font-size: 10px;
            page-break-inside: auto;
        }
        table.timetable tr { 
            page-break-inside: avoid; 
            page-break-after: auto; 
        }
        table.timetable th, table.timetable td {
            border: 1px solid black;
            padding: 4px;
            text-align: center;
            vertical-align: middle;
        }
        table.timetable th {
            background-color: #f0f0f0;
            font-weight: bold;
        }
        .day-column {
            font-weight: bold;
            width: 30px;
            /* Removed rotation to prevent layout errors in xhtml2pdf */
            vertical-align: middle;
            white-space: nowrap; 
        }
        .section-column {
            color: red;
            font-weight: bold;
            width: 60px;
        }
        .period-row th {
            background-color: #ffffff !important;
        }
    </style>
    """
    
    html = [style]
    html.append('<div class="timetable-container">')
    
    # Header
    html.append('<div class="timetable-header">')
    html.append('<div>COURSE WISE TIME TABLE</div>')
    html.append(f'<div>SESSION: 2025-26</div>')
    html.append('</div>')
    
    html.append('<div class="meta-info">')
    if department: html.append(f'<div>DEPARTMENT: {department}</div>')
    if course: html.append(f'<div>COURSE: {course}</div>')
    if semester: html.append(f'<div style="text-align: right;">SEMESTER: {semester}</div>')
    if room: html.append(f'<div style="text-align: right;">ROOM: {room}</div>')
    html.append('</div>')
    
    # Table Start
    html.append('<table class="timetable">')
    
    # Header Rows
    # Period Numbers
    html.append('<tr class="period-row">')
    html.append('<th>Period</th>') # For Day/Section column
    html.append('<th></th>')       # Placeholder
    for i, _ in enumerate(time_slots, 1):
        html.append(f'<th>{i}</th>')
    html.append('</tr>')
    
    # Time Slots
    html.append('<tr>')
    html.append('<th>Time:</th>')
    html.append('<th></th>')
    for slot in time_slots:
        html.append(f'<th>{slot}</th>')
    html.append('</tr>')
    
    # Body
    for day in existing_days:
        day_sections = [s for s in sections if not df[(df['day'] == day) & (df['section'] == s)].empty]
        if not day_sections:
            continue
            
        row_span = len(day_sections)
        
        for idx, section in enumerate(day_sections):
            html.append('<tr>')
            
            # Day column (merged)
            if idx == 0:
                html.append(f'<td rowspan="{row_span}" class="day-column">{day}</td>')
            
            # Section column
            html.append(f'<td class="section-column">{section}</td>')
            
            # Time slots
            for slot in time_slots:
                key = (day, section, slot)
                content = schedule_map.get(key, "")
                html.append(f'<td>{content}</td>')
            
            html.append('</tr>')
            
    html.append('</table>')
    html.append('</div>')
    
    return "\n".join(html)


def create_pdf(html_content: str) -> Optional[bytes]:
    """
    Convert HTML string to PDF bytes
    """
    result = io.BytesIO()
    
    # Wrap in basic HTML structure for PDF generation
    full_html = f"""
    <html>
    <head>
        <meta charset="UTF-8">
    </head>
    <body>
        {html_content}
    </body>
    </html>
    """
    
    # Convert HTML to PDF
    pdf = pisa.pisaDocument(io.BytesIO(full_html.encode("UTF-8")), result)
    
    if not pdf.err:
        return result.getvalue()
    return None




