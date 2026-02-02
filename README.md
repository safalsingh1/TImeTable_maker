# 📚 Timetable Management System

A Streamlit-based web application for managing academic timetables with role-based access control.

## Features

- **Authentication System**: Simple login with Admin and Department In-charge roles
- **Role-Based Access Control**:
  - **Admin**: Upload Excel files, view all departments, edit any timetable entry
  - **In-charge**: View and edit ONLY their department's timetable
- **Excel Upload**: Bulk import timetable data from Excel files
- **Conflict Detection**: Prevents scheduling the same faculty member at overlapping times
- **Inline Editing**: Edit timetable entries directly in the web interface
- **Data Persistence**: All data stored in SQLite database

## Installation

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Application**:
   ```bash
   streamlit run app.py
   ```

3. **Access the Application**:
   - The app will open automatically in your browser
   - If not, navigate to: `http://localhost:8501`

## Default User Credentials

### Administrator
- **Username**: `admin`
- **Password**: `admin123`
- **Permissions**: Can upload Excel files, view all departments, edit any row

### Department In-charges
- **CSE**: Username: `cse_incharge`, Password: `cse123`
- **ECE**: Username: `ece_incharge`, Password: `ece123`
- **EEE**: Username: `eee_incharge`, Password: `eee123`
- **MECH**: Username: `mech_incharge`, Password: `mech123`
- **Permissions**: Can view and edit ONLY their department's rows

## Excel File Format

The uploaded Excel file must contain the following columns:

| Column Name   | Description                          |
|---------------|--------------------------------------|
| Department    | Department name (CSE, ECE, etc.)     |
| Course        | Course name (B.Tech CSE, etc.)       |
| Semester      | Semester (I, II, III, IV, V, VI)     |
| Section       | Section (A, B, C, etc.)              |
| Day           | Day of the week (Monday, Tuesday...) |
| Time          | Time slot (9:00 AM, 10:00 AM, etc.)  |
| Subject Code  | Subject code (CS101, etc.)           |
| Subject Name  | Subject name                         |
| Faculty Name  | Faculty member name                  |
| Room          | Room number or lab name              |

### Example:
```
CSE, B.Tech (CSE), VI, A, Monday, 9:00 AM, CS601, Machine Learning, Dr. John Doe, Room 301
```

## How to Use

### For Administrators

1. **Login** with admin credentials
2. **Navigate** to "Upload Timetable" page
3. **Upload** an Excel file with timetable data
4. **View/Edit** timetable entries from any department
5. **Save** changes (conflict detection applied automatically)

### For Department In-charges

1. **Login** with department in-charge credentials
2. **View** timetable entries for your department only
3. **Edit** subject name, faculty name, room, or time slot
4. **Save** changes (permission and conflict checks applied)

## Security Note

⚠️ **WARNING**: This application stores passwords in **plain text** for simplicity. This is NOT suitable for production use. For real-world deployment, implement proper password hashing (bcrypt, argon2, etc.) and use HTTPS.

## Technical Stack

- **Frontend + Backend**: Streamlit
- **Language**: Python 3.8+
- **Database**: SQLite
- **Data Processing**: pandas, openpyxl

## Project Structure

```
timetable_maker/
├── app.py              # Main Streamlit application
├── db.py               # Database operations
├── logic.py            # Business logic and validation
├── requirements.txt    # Python dependencies
├── README.md          # This file
└── instance/
    └── timetable.db   # SQLite database (created automatically)
```

## Troubleshooting

### Database is locked
- Close all connections to the database
- Restart the Streamlit app

### Excel upload fails
- Verify all required columns are present
- Check for special characters in column names
- Ensure the file is in .xlsx or .xls format

### Changes not saving
- Check if you have permission to edit the row (department match for in-charges)
- Verify no faculty conflicts exist
- Check browser console for errors

## License

MIT License - Feel free to use and modify as needed.
