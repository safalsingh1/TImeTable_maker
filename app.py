"""
Streamlit Timetable Management System
Main application entry point
"""

import streamlit as st
import pandas as pd
import db
import logic

# Page configuration
st.set_page_config(
    page_title="Timetable Management System",
    page_icon="📚",
    layout="wide"
)

# Initialize database on first run
db.init_db()

# Initialize session state
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user = None


def logout():
    """Logout user and clear session"""
    st.session_state.logged_in = False
    st.session_state.user = None
    st.rerun()


def login_page():
    """Display login page"""
    st.title("🔐 Timetable Management System")
    st.markdown("### Login to Continue")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submit = st.form_submit_button("Login", use_container_width=True)
            
            if submit:
                user = db.get_user(username, password)
                if user:
                    st.session_state.logged_in = True
                    st.session_state.user = user
                    st.success(f"Welcome, {user['username']}!")
                    st.rerun()
                else:
                    st.error("Invalid username or password")
        
        # Display test credentials
        st.markdown("---")
        st.markdown("#### 🧪 Test Credentials")
        st.code("""
Admin:
  Username: admin
  Password: admin123

CSE In-charge:
  Username: cse_incharge
  Password: cse123

ECE In-charge:
  Username: ece_incharge
  Password: ece123
        """)


def upload_page():
    """Admin-only page for uploading timetable Excel file"""
    st.title("📤 Upload Timetable")
    
    # Check if user is admin
    if st.session_state.user['role'] != "ADMIN":
        st.error("⛔ Access Denied: Only administrators can upload timetables")
        return
    
    st.markdown("### Upload Excel File(s)")
    st.info("📋 **Required columns:** Department, Course, Semester, Section, Day, Time Slot, Subject Code, Subject Name, Faculty Name, Room/Lab")
    
    # Allow multiple files
    uploaded_files = st.file_uploader("Choose Excel file(s)", type=['xlsx', 'xls'], accept_multiple_files=True)
    
    # Upload Mode Selection
    upload_mode = st.radio("Upload Mode:", ["Replace Existing Data", "Append to Existing Data"])
    
    if uploaded_files:
        st.write(f"Selected {len(uploaded_files)} file(s)")
        
        # Show preview of first file
        with st.expander("📄 Preview Data (First File)"):
            try:
                preview_df = pd.read_excel(uploaded_files[0], sheet_name=0, nrows=10)
                st.dataframe(preview_df, use_container_width=True)
            except Exception as e:
                st.error(f"Error reading file preview: {e}")
        
        # Upload button
        button_label = "Upload and Replace All" if upload_mode == "Replace Existing Data" else "Upload and Append"
        
        if st.button(button_label, type="primary"):
            success_count = 0
            error_count = 0
            errors = []
            
            try:
                # Clear existing data ONLY if Replace mode is selected
                if upload_mode == "Replace Existing Data":
                    db.delete_all_timetable()
                    st.toast("Cleared existing data")
                
                # Process each file
                progress_bar = st.progress(0)
                
                for idx, file in enumerate(uploaded_files):
                    try:
                        # Reset file pointer
                        file.seek(0)
                        
                        # Validate structure
                        is_valid, message = logic.validate_excel_structure(file)
                        
                        if not is_valid:
                            error_count += 1
                            errors.append(f"{file.name}: {message}")
                            continue

                        # Reset pointer again for parsing
                        file.seek(0)
                        
                        # Parse Excel
                        timetable_df, faculty_df = logic.parse_excel_to_dataframes(file)
                        
                        # Load data
                        db.load_timetable_to_db(timetable_df)
                        db.load_faculty_to_db(faculty_df)
                        
                        success_count += 1
                        
                    except Exception as e:
                        error_count += 1
                        errors.append(f"{file.name}: {str(e)}")
                    
                    # Update progress
                    progress_bar.progress((idx + 1) / len(uploaded_files))
                
                # Summary
                if success_count > 0:
                    st.success(f"✅ Successfully processed {success_count} file(s)!")
                    if upload_mode == "Replace Existing Data":
                        st.info("Replaced existing database with new data.")
                    else:
                        st.info("Appended data to existing database.")
                    st.balloons()
                
                if error_count > 0:
                    st.error(f"❌ Failed to process {error_count} file(s):")
                    for err in errors:
                        st.text(f"• {err}")
                        
            except Exception as e:
                st.error(f"❌ Critical Error: {str(e)}")



def view_edit_page():
    """Page for viewing and editing timetable"""
    st.title("📅 View & Edit Timetable")
    
    user = st.session_state.user
    
    # Display user context
    col1, col2 = st.columns([3, 1])
    with col1:
        if user['role'] == "ADMIN":
            st.info("👤 **Viewing as:** Administrator (All Departments)")
        else:
            st.info(f"👤 **Viewing as:** {user['department']} Department In-charge")
    
    # Fetch timetable based on role
    if user['role'] == "ADMIN":
        df = db.get_timetable()
    else:
        df = db.get_timetable(department_filter=user['department'])
    
    if df.empty:
        st.warning("📭 No timetable data available. Please upload a timetable first.")
        return
    
    # Create tabs
    tab_list, tab_grid = st.tabs(["📝 List View (Editable)", "🗓️ Matrix View (Read-Only)"])
    
    # --- LIST VIEW ---
    with tab_list:
        st.markdown(f"### Total Entries: {len(df)}")
        st.markdown("#### 📝 Edit Timetable (You can edit: Subject Name, Faculty Name, Room)")
        
        # Add Room Filter for Edit View
        rooms_list = sorted(df['room'].dropna().unique().tolist())
        selected_room_edit = st.selectbox("Filter by Room:", ["All"] + rooms_list, key="edit_room_filter")
        
        # Filter dataframe for editor
        edit_view_df = df.copy()
        if selected_room_edit != "All":
            edit_view_df = df[df['room'] == selected_room_edit]
        
        # Configure column settings
        column_config = {
            "id": st.column_config.NumberColumn("ID", disabled=True, width="small"),
            "department": st.column_config.TextColumn("Department", disabled=True, width="medium"),
            "course": st.column_config.TextColumn("Course", disabled=True, width="medium"),
            "semester": st.column_config.TextColumn("Semester", disabled=True, width="small"),
            "section": st.column_config.TextColumn("Section", disabled=True, width="small"),
            "day": st.column_config.TextColumn("Day", disabled=True, width="medium"),
            "time_slot": st.column_config.TextColumn("Time Slot", disabled=True, width="medium"),
            "subject_code": st.column_config.TextColumn("Subject Code", disabled=True, width="medium"),
            "subject_name": st.column_config.TextColumn("Subject Name", disabled=False, width="large"),
            "faculty_name": st.column_config.TextColumn("Faculty Name", disabled=False, width="large"),
            "room": st.column_config.TextColumn("Room", disabled=False, width="small"),
        }
        
        # Store original dataframe in session state for comparison
        if 'original_df' not in st.session_state:
            st.session_state.original_df = df.copy()
        
        # Editable data editor
        edited_df = st.data_editor(
            edit_view_df,
            column_config=column_config,
            use_container_width=True,
            num_rows="fixed",
            key="timetable_editor"
        )
        
        # Save button
        col1, col2, col3 = st.columns([1, 1, 4])
        with col1:
            if st.button("💾 Save Changes", type="primary"):
                save_changes(df, edited_df, user)
        with col2:
            if st.button("🔄 Reload Data"):
                st.session_state.original_df = db.get_timetable(
                    department_filter=user['department'] if user['role'] == "INCHARGE" else None
                )
                st.rerun()

    # --- GRID VIEW ---
    with tab_grid:
        st.markdown("### 🗓️ Weekly Timetable")
        st.info("Select filters to view the timetable.")
        
        # Filter Layout
        col_f1, col_f2, col_f3 = st.columns(3)
        
        # Get unique values for filters
        courses = sorted(df['course'].dropna().unique().tolist())
        semesters = sorted(df['semester'].dropna().unique().tolist())
        rooms = sorted(df['room'].dropna().unique().tolist())
        
        with col_f1:
            selected_course = st.selectbox("Select Course", ["All"] + courses)
        with col_f2:
            selected_semester = st.selectbox("Select Semester", ["All"] + semesters)
        with col_f3:
            selected_room = st.selectbox("Select Room", ["All"] + rooms)
        
        # Filter Logic
        filtered_df = df.copy()
        if selected_course != "All":
            filtered_df = filtered_df[filtered_df['course'] == selected_course]
        if selected_semester != "All":
            filtered_df = filtered_df[filtered_df['semester'] == selected_semester]
        if selected_room != "All":
            filtered_df = filtered_df[filtered_df['room'] == selected_room]
            
        if filtered_df.empty:
            st.warning("No data found for selected filters.")
        else:
            # Determine header info
            dept_name = user['department'] if user.get('department') else "All Departments"
            # If admin viewing all, try to infer from data if unique
            if user['role'] == 'ADMIN' and len(filtered_df['department'].unique()) == 1:
                dept_name = filtered_df['department'].iloc[0]
            
            course_text = selected_course if selected_course != "All" else "All Courses"
            sem_text = selected_semester if selected_semester != "All" else ""
            room_text = selected_room if selected_room != "All" else ""

            # Generate HTML View
            html_view = logic.generate_html_timetable(filtered_df, dept_name, course_text, sem_text, room_text)
            
            # Display HTML (using markdown for better height control than iframe sometimes, but iframe is safer for defined css)
            # Using iframe
            st.components.v1.html(html_view, height=600, scrolling=True)
            
            # PDF Download
            col_d1, col_d2 = st.columns([1, 4])
            with col_d1:
                pdf_bytes = logic.create_pdf(html_view)
                if pdf_bytes:
                    file_name_parts = ["timetable", dept_name]
                    if course_text != "All Courses": file_name_parts.append(course_text)
                    if room_text: file_name_parts.append(f"Room_{room_text}")
                    
                    st.download_button(
                        label="📄 Download PDF",
                        data=pdf_bytes,
                        file_name=f"{'_'.join(file_name_parts)}.pdf",
                        mime="application/pdf",
                        type="primary"
                    )
                else:
                    st.error("Could not generate PDF")




def save_changes(original_df, edited_df, user):
    """Save edited timetable changes with validation"""
    changes_made = 0
    errors = []
    
    # Find changed rows
    for idx in range(len(edited_df)):
        original_row = original_df.iloc[idx]
        edited_row = edited_df.iloc[idx]
        
        # Check if row was modified
        if not original_row.equals(edited_row):
            row_id = int(edited_row['id'])
            row_dept = edited_row['department']
            
            # Check edit permission
            can_edit, reason = logic.can_user_edit_row(user['role'], user.get('department'), row_dept)
            if not can_edit:
                errors.append(f"Row {row_id}: {reason}")
                continue
            
            # Check for faculty conflicts
            if edited_row['faculty_name'] != original_row['faculty_name'] or \
               edited_row['day'] != original_row['day'] or \
               edited_row['time_slot'] != original_row['time_slot']:
                
                has_conflict = logic.check_faculty_conflict(
                    edited_row['faculty_name'],
                    edited_row['day'],
                    edited_row['time_slot'],
                    exclude_row_id=row_id
                )
                
                if has_conflict:
                    errors.append(
                        f"Row {row_id}: Faculty '{edited_row['faculty_name']}' "
                        f"already has a class on {edited_row['day']} at {edited_row['time_slot']}"
                    )
                    continue
            
            # Prepare updates
            updates = {}
            editable_columns = ['time_slot', 'subject_name', 'faculty_name', 'room']
            
            for col in editable_columns:
                if edited_row[col] != original_row[col]:
                    updates[col] = edited_row[col]
            
            if updates:
                try:
                    db.update_timetable_row(row_id, updates)
                    changes_made += 1
                except Exception as e:
                    errors.append(f"Row {row_id}: Database error - {str(e)}")
    
    # Display results
    if changes_made > 0:
        st.success(f"✅ Successfully saved {changes_made} change(s)")
        # Update original_df in session state
        st.session_state.original_df = edited_df.copy()
    
    if errors:
        st.error("❌ **Errors occurred:**")
        for error in errors:
            st.error(f"  • {error}")
    
    if changes_made == 0 and not errors:
        st.info("ℹ️ No changes detected")


def main():
    """Main application logic"""
    
    if not st.session_state.logged_in:
        login_page()
    else:
        # Sidebar
        with st.sidebar:
            st.markdown("### 👤 User Information")
            st.write(f"**Username:** {st.session_state.user['username']}")
            st.write(f"**Role:** {st.session_state.user['role']}")
            if st.session_state.user['department']:
                st.write(f"**Department:** {st.session_state.user['department']}")
            
            st.markdown("---")
            
            # Navigation
            st.markdown("### 📍 Navigation")
            
            pages = ["View & Edit Timetable"]
            if st.session_state.user['role'] == "ADMIN":
                pages.insert(0, "Upload Timetable")
            
            selected_page = st.radio("Go to:", pages, label_visibility="collapsed")
            
            st.markdown("---")
            
            if st.button("🚪 Logout", use_container_width=True):
                logout()
        
        # Page routing
        if selected_page == "Upload Timetable":
            upload_page()
        else:
            view_edit_page()


if __name__ == "__main__":
    main()
