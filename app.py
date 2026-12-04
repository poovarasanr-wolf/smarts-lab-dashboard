"""SMARTS LAB — entry point: configuration, sidebar chrome, and page navigation."""

import streamlit as st

from auth import is_logged_in
from config import ASSISTANT_PROFILE, INCHARGE_PROFILE, LOGO_PATH
from db import init_db
from ui import render_brand, render_button_colors, render_institution_header

st.set_page_config(
    page_title="SMARTS LAB — Inventory & Stock Management",
    page_icon=str(LOGO_PATH) if LOGO_PATH.is_file() else "⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.session_state.setdefault("auth_role", None)
init_db()

render_institution_header()
render_button_colors()

with st.sidebar:
    render_brand()

    st.markdown("---")

    role = st.session_state.auth_role
    if role == "INCHARGE":
        st.success(f"**{INCHARGE_PROFILE['name']}**\n\n*Lab In-Charge (Level 1 Approver)*")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            st.session_state.auth_role = None
            st.rerun()
    elif role == "ASSISTANT":
        st.success(f"**{ASSISTANT_PROFILE['name']}**\n\n*Lab Assistant In-Charge*")
        if st.button("Log out", icon=":material/logout:", width="stretch"):
            st.session_state.auth_role = None
            st.rerun()
    else:
        st.info("Students can view live stock and submit loan requests.")

navigation = st.navigation(
    [
        st.Page(
            "app_pages/1_live_stock.py",
            title="Live stock catalog",
            icon=":material/inventory_2:",
            default=True,
        ),
        st.Page(
            "app_pages/2_requisition.py",
            title="Student requisition form",
            icon=":material/request_quote:",
        ),
        st.Page(
            "app_pages/3_transfers.py",
            title="Inter-lab movements",
            icon=":material/swap_horiz:",
        ),
        st.Page(
            "app_pages/4_incharge.py",
            title="Lab in-charge portal",
            icon=":material/supervisor_account:",
        ),
        st.Page(
            "app_pages/5_assistant.py",
            title="Lab assistant admin portal",
            icon=":material/build:",
        ),
        st.Page(
            "app_pages/6_student_request.py",
            title="Student request (QR)",
            icon=":material/qr_code:",
            url_path="student-request",
            visibility="hidden",
        ),
        st.Page(
            "app_pages/7_track_request.py",
            title="Track request",
            icon=":material/search:",
            url_path="track-request",
            visibility="hidden",
        ),
        st.Page(
            "app_pages/8_letter_print.py",
            title="Print letter",
            icon=":material/print:",
            url_path="letter-print",
            visibility="hidden",
        ),
        st.Page(
            "app_pages/9_qr_print.py",
            title="Print QR poster",
            icon=":material/print:",
            url_path="qr-print",
            visibility="hidden",
        ),
    ]
)

if is_logged_in("INCHARGE") or is_logged_in("ASSISTANT"):
    st.caption("Signed in as a lab administrator.")

navigation.run()
