"""Regression checks run with Streamlit's AppTest (no browser required)."""

import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

import streamlit as st  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
APP = PROJECT / "app.py"
DB = PROJECT / "smarts_lab_system.db"
PAGES = [
    "app_pages/1_live_stock.py",
    "app_pages/2_requisition.py",
    "app_pages/3_transfers.py",
    "app_pages/4_incharge.py",
    "app_pages/5_assistant.py",
    "app_pages/6_student_request.py",
    "app_pages/7_track_request.py",
    "app_pages/8_letter_print.py",
    "app_pages/9_qr_print.py",
]


def fresh_app() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=120).run()


def assert_clean(test: AppTest, context: str) -> None:
    assert not test.exception, f"{context}: {[e.message for e in test.exception]}"


def test_initial_page() -> None:
    at = fresh_app()
    assert_clean(at, "initial page")
    assert any("Live stock" in str(element.proto) for element in at.get("html"))


def test_all_pages() -> None:
    at = fresh_app()
    for page in PAGES:
        at.switch_page(page).run()
        assert_clean(at, page)


def test_search_regex_characters_are_literal() -> None:
    at = fresh_app()
    search = [i for i in at.text_input if "Search component" in i.label]
    assert search, "stock search box not found"
    search[0].set_value("(").run()
    assert_clean(at, "literal search for '('")


def test_admin_logins() -> None:
    # PINs come from the gitignored secrets file. A fresh clone without secrets
    # skips this check rather than embedding real credentials in the repo.
    try:
        pins = {
            "INCHARGE": st.secrets["auth"]["incharge_pin"],
            "ASSISTANT": st.secrets["auth"]["assistant_pin"],
        }
    except (KeyError, FileNotFoundError, TypeError):
        return
    for page, role in ((PAGES[3], "INCHARGE"), (PAGES[4], "ASSISTANT")):
        at = fresh_app()
        at.switch_page(page).run()
        pin_box = [i for i in at.text_input if "PIN" in i.label]
        login_button = [b for b in at.button if b.label == "Log in"]
        assert pin_box and login_button, f"login controls missing on {page}"
        pin_box[0].set_value(pins[role])
        login_button[0].click().run()
        assert_clean(at, f"login {role}")
        assert at.session_state["auth_role"] == role
        assert len(at.tabs) >= 5, f"admin tabs missing on {page}"


def test_stock_balance_invariant() -> None:
    with sqlite3.connect(DB) as conn:
        bad = conn.execute(
            "SELECT id, description FROM stock "
            "WHERE balance < 0 OR balance != (total_count - issued - damage)"
        ).fetchall()
    assert not bad, f"inconsistent stock rows: {bad}"


def test_student_letter_table_exists() -> None:
    with sqlite3.connect(DB) as conn:
        columns = [
            row[1]
            for row in conn.execute("PRAGMA table_info(student_letter_requests)")
        ]
    for column in (
        "uid", "roll_number", "status", "items_json", "linked_request_id",
        "usage_type", "incharge_usage_type",
    ):
        assert column in columns, f"missing column: {column}"


def test_qr_and_letter_generation() -> None:
    from letter import build_letter_pdf, render_letter_html
    from qr import qr_png_bytes

    png = qr_png_bytes("http://localhost:1111/student-request")
    assert png.startswith(b"\x89PNG\r\n\x1a\n")

    record = {
        "uid": "SL-TEST-0001",
        "student_name": "Test Student",
        "roll_number": "TEST001",
        "student_school": "SCOPE",
        "phone": "9000000000",
        "from_date": "2026-12-10",
        "to_date": "2026-12-20",
        "purpose_regarding": "Capstone project",
        "usage_type": "BORROW_OUTSIDE",
        "incharge_usage_type": "INSIDE_LAB",
        "request_category": "EQUIPMENTS",
        "comments": "Please provide two units.",
        "faculty_name": "Test Faculty",
        "faculty_emp_id": "T001",
        "faculty_mobile": "9000000001",
        "faculty_school": "SCOPE",
        "items_json": '[{"description":"360 LIDAR","category":"Sensor","quantity":1}]',
        "incharge_approval_date": "2026-12-02 10:00:00",
        "assistant_approval_date": "2026-12-03 10:00:00",
    }
    pdf = build_letter_pdf(record)
    assert pdf.startswith(b"%PDF")
    printable = render_letter_html(record)
    assert "APPROVED_BY_INCHARGE" in printable
    assert "APPROVED_BY_LAB-ASSIST" in printable
    assert "EQUIPMENTS UTILIZATION REQUEST" in printable
    assert "Please provide two units." in printable
    assert "Usage Scope" in printable
    assert "Outside Lab Use" in printable
    assert "Inside Use Only" in printable
    assert "Lab In-Charge approved" not in printable
    assert "Borrow Outside Lab" not in printable


def test_rejected_letter_markers() -> None:
    from letter import render_letter_html

    record = {
        "uid": "SL-TEST-REJECT",
        "student_name": "Rejected Student",
        "roll_number": "REJ001",
        "student_school": "SCOPE",
        "phone": "9000000000",
        "from_date": "2026-12-10",
        "to_date": "2026-12-20",
        "purpose_regarding": "Test rejection",
        "request_category": "COMPONENTS",
        "comments": "",
        "faculty_name": "Dr. F",
        "faculty_emp_id": "E1",
        "faculty_mobile": "9000000001",
        "faculty_school": "SCOPE",
        "items_json": '[{"description":"360 LIDAR","category":"Sensor","quantity":1}]',
        "incharge_approval_date": None,
        "incharge_rejection_date": "2026-12-03 10:00:00",
        "assistant_approval_date": None,
        "assistant_rejection_date": None,
    }
    printable = render_letter_html(record)
    assert "REJECTED_BY_INCHARGE" in printable
    assert "APPROVED_BY_INCHARGE" not in printable
    assert "Inside Use Only" not in printable


def test_usage_scope_short_labels() -> None:
    from letter import render_letter_html

    base = {
        "uid": "SL-TEST-SCOPE",
        "student_name": "Student",
        "roll_number": "R1",
        "student_school": "SCOPE",
        "phone": "9000000000",
        "from_date": "2026-12-10",
        "to_date": "2026-12-20",
        "purpose_regarding": "Project",
        "request_category": "COMPONENTS",
        "comments": "",
        "faculty_name": "Dr. F",
        "faculty_emp_id": "E1",
        "faculty_mobile": "9000000001",
        "faculty_school": "SCOPE",
        "items_json": "[]",
        "incharge_approval_date": "2026-12-04 10:00:00",
    }
    cases = (
        ("BORROW_OUTSIDE", "INSIDE_LAB", "Outside Lab Use", "Inside Use Only"),
        ("INSIDE_LAB", "INSIDE_LAB", "Inside Use", "Inside Use Only"),
        ("BORROW_OUTSIDE", "BORROW_OUTSIDE", "Outside Lab Use", "Outside Lab Use Permit"),
    )
    for student, incharge, body_text, approved_text in cases:
        record = dict(base, usage_type=student, incharge_usage_type=incharge)
        printable = render_letter_html(record)
        assert f"<b>Usage Scope:</b> {body_text}" in printable
        assert approved_text in printable
        assert "Lab In-Charge approved" not in printable
        assert "Borrow Outside Lab" not in printable
