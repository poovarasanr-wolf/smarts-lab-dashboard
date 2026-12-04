"""Shared student component request form used by both student-facing URLs."""

import datetime
import json
import re

import streamlit as st

from db import get_db, get_student_request, load_stock, save_student_request
from letter import build_letter_pdf
from ui import render_student_lookup


def _confirmation(uid: str) -> None:
    st.success(f"Request submitted successfully — **Request ID: {uid}**")
    st.info(
        "Status: **PENDING_SIGNATURE**. Download the letter, get it signed, "
        "then bring it to the lab."
    )
    st.download_button(
        "Download PDF",
        data=build_letter_pdf(st.session_state["letter_record"]),
        file_name=f"{uid}_request_letter.pdf",
        mime="application/pdf",
        icon=":material/download:",
        width="stretch",
    )
    st.link_button(
        "Print letter",
        f"/letter-print?uid={uid}",
        icon=":material/print:",
        width="stretch",
    )
    if st.button("Submit another request", width="stretch"):
        for key in ("letter_uid", "letter_record"):
            st.session_state.pop(key, None)
        st.rerun()


def render_student_request() -> None:
    st.title("Student component request")
    st.caption(
        "Submit your requirement, then download the signed-format request letter. "
        "You can download it again any time using your register number, Request ID, or mobile number."
    )

    stock = load_stock()
    available = stock[stock["balance"] > 0].sort_values("description")

    if "letter_uid" in st.session_state:
        _confirmation(st.session_state["letter_uid"])
    else:
        if available.empty:
            st.error("No components are currently available in SMARTS Lab.")
        else:
            request_category = st.segmented_control(
                "Request for",
                ["LAB", "SYSTEMS", "COMPONENTS", "EQUIPMENTS"],
                default="COMPONENTS",
                key="request_category",
            )
            st.html(
                f"""
                <div style="display:inline-block;background:rgba(4,120,87,0.12);
                            border:1px solid #047857;border-radius:6px;padding:5px 12px;
                            font-weight:800;color:#047857;margin:4px 0 12px;">
                    ✓ {request_category} selected
                </div>
                """
            )
            st.markdown("#### 1. Select components")
            lookup = dict(zip(available["description"], available["balance"]))
            selected = st.multiselect(
                "Required components",
                available["description"].tolist(),
                placeholder="Search from the live stock list...",
            )
            quantities: dict[str, int] = {}
            if selected:
                columns = st.columns(min(3, len(selected)))
                for index, item in enumerate(selected):
                    with columns[index % len(columns)]:
                        quantities[item] = st.number_input(
                            f"**{item}** (available: {lookup[item]})",
                            min_value=1,
                            max_value=int(lookup[item]),
                            value=1,
                            key=f"student_qty_{item}",
                        )

            st.markdown("---")
            with st.form("student_letter_form"):
                st.markdown("#### 2. Requirement details")
                c1, c2 = st.columns(2)
                with c1:
                    from_date = st.date_input(
                        "Required from", min_value=datetime.date.today()
                    )
                    to_date = st.date_input("Return on", min_value=datetime.date.today())
                    purpose = st.text_area(
                        "Purpose regarding",
                        placeholder="Course project, capstone, competition...",
                    )
                with c2:
                    usage_type = st.radio(
                        "Usage scope",
                        ["INSIDE_LAB", "BORROW_OUTSIDE"],
                        index=0,
                        format_func=lambda value: (
                            "Inside lab use only"
                            if value == "INSIDE_LAB"
                            else "Borrow outside lab"
                        ),
                    )

                st.html(
                    """
                    <div style="color:#1F3A93;font-size:1.3rem;font-weight:800;
                                margin:14px 0 4px;">
                        3. Student details
                        <span style="color:#DC2626;font-size:1rem;">(required)</span>
                    </div>
                    """
                )
                c3, c4 = st.columns(2)
                with c3:
                    student_name = st.text_input("Student name", key="student_name")
                    roll_number = st.text_input(
                        "Register / roll number", key="student_roll"
                    )
                    student_school = st.text_input(
                        "School / department", placeholder="e.g. SCOPE", key="student_school"
                    )
                with c4:
                    year_of_study = st.text_input(
                        "Year of study", placeholder="e.g. 3rd year", key="student_year"
                    )
                    email = st.text_input("Email address", key="student_email")
                    phone = st.text_input("Mobile number", key="student_phone")

                st.html(
                    """
                    <div style="color:#1F3A93;font-size:1.3rem;font-weight:800;
                                margin:14px 0 4px;">
                        4. Referring faculty details
                        <span style="color:#DC2626;font-size:1rem;">(required)</span>
                    </div>
                    """
                )
                c5, c6 = st.columns(2)
                with c5:
                    faculty_name = st.text_input(
                        "Referring faculty name", key="faculty_name"
                    )
                    faculty_emp_id = st.text_input(
                        "Faculty employee ID", key="faculty_empid"
                    )
                with c6:
                    faculty_mobile = st.text_input(
                        "Faculty mobile number", key="faculty_mobile"
                    )
                    faculty_school = st.text_input(
                        "Faculty school", placeholder="e.g. SCOPE", key="faculty_school"
                    )

                st.html(
                    """
                    <div style="color:#1F3A93;font-size:1.15rem;font-weight:800;
                                margin:14px 0 4px;">Comments</div>
                    """
                )
                comments = st.text_area(
                    "Comments",
                    placeholder="Any additional notes for the lab in-charge...",
                    label_visibility="collapsed",
                    key="student_comments",
                )

                submitted = st.form_submit_button(
                    "Submit request",
                    type="primary",
                    key="student_submit",
                    width="stretch",
                )

                if submitted:
                    required_text = [
                        student_name,
                        roll_number,
                        student_school,
                        faculty_name,
                        faculty_school,
                        purpose,
                    ]
                    if not selected:
                        st.error("Select at least one component.")
                    elif not all(value and value.strip() for value in required_text):
                        st.error("Please fill in all student, faculty and purpose fields.")
                    elif not re.fullmatch(r"\+?\d{10,15}", phone.strip()):
                        st.error("Enter a valid 10–15 digit mobile number.")
                    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
                        st.error("Enter a valid email address.")
                    elif to_date < from_date:
                        st.error("Return date cannot be earlier than the required date.")
                    else:
                        with get_db() as conn:
                            conn.execute("BEGIN IMMEDIATE")
                            for description, quantity in quantities.items():
                                row = conn.execute(
                                    "SELECT balance FROM stock WHERE description = ?",
                                    (description,),
                                ).fetchone()
                                if not row or int(row["balance"]) < int(quantity):
                                    conn.rollback()
                                    st.error(
                                        f"Stock changed: {description} is no longer "
                                        "available in that quantity. Please refresh."
                                    )
                                    st.stop()
                            conn.commit()

                        items = [
                            {
                                "description": description,
                                "category": str(
                                    stock[stock["description"] == description][
                                        "category"
                                    ].iloc[0]
                                ),
                                "quantity": int(quantity),
                            }
                            for description, quantity in quantities.items()
                        ]
                        uid = save_student_request(
                            {
                                "student_name": student_name.strip(),
                                "roll_number": roll_number.strip().upper(),
                                "student_school": student_school.strip(),
                                "year_of_study": year_of_study.strip(),
                                "email": email.strip(),
                                "phone": phone.strip(),
                                "from_date": str(from_date),
                                "to_date": str(to_date),
                                "purpose_regarding": purpose.strip(),
                                "usage_type": usage_type,
                                "request_category": request_category,
                                "comments": comments.strip(),
                                "faculty_name": faculty_name.strip(),
                                "faculty_emp_id": faculty_emp_id.strip().upper(),
                                "faculty_mobile": faculty_mobile.strip(),
                                "faculty_school": faculty_school.strip(),
                                "items_json": json.dumps(items),
                                "items_summary": ", ".join(
                                    f"{item['description']} (x{item['quantity']})"
                                    for item in items
                                ),
                            }
                        )
                        st.session_state["letter_uid"] = uid
                        st.session_state["letter_record"] = dict(
                            get_student_request(uid)
                        )
                        st.rerun()

    st.markdown("---")
    render_student_lookup(prefix="student_page")
