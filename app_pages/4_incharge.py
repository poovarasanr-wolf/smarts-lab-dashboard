"""Portal 4: lab in-charge control center (first-level approval)."""

import datetime
import io
import json

import pandas as pd
import streamlit as st

from auth import is_logged_in, render_login
from config import INCHARGE_PROFILE, SAFE_REQUEST_COLUMNS
from db import (
    approve_student_request_incharge,
    load_all_requests,
    reject_student_request,
    load_stock,
    load_student_letter_requests,
    load_transfers,
    update_request_status,
)
from ui import render_detail_rows, render_profile_card

if not is_logged_in("INCHARGE"):
    render_login(
        role="INCHARGE",
        secret_key="incharge_pin",
        title="Lab in-charge login",
        caption="Level 1 administrative and request approval portal.",
        authorized_name=INCHARGE_PROFILE["name"],
    )
    st.stop()

st.title(f"{INCHARGE_PROFILE['name']} — supervision center")
render_profile_card(INCHARGE_PROFILE, "Lab in-charge • level 1 approver")


def filter_records(df: pd.DataFrame, query: str, id_column: str = "request_id") -> pd.DataFrame:
    if df.empty or not query.strip():
        return df
    needle = query.strip().lower()
    columns = [
        "student_name",
        "roll_number",
        "phone",
        "faculty_name",
        "items_summary",
        id_column,
    ]
    mask = pd.Series(False, index=df.index)
    for column in columns:
        if column in df.columns:
            mask |= df[column].astype(str).str.lower().str.contains(needle, regex=False)
    return df[mask]


def download_csv(df: pd.DataFrame, file_name: str) -> None:
    buffer = io.StringIO()
    df.to_csv(buffer, index=False)
    st.download_button(
        "Download CSV",
        data=buffer.getvalue(),
        file_name=file_name,
        mime="text/csv",
        icon=":material/download:",
        width="stretch",
    )


tab_pending, tab_loans, tab_transfers, tab_stock, tab_audit = st.tabs(
    [
        "Pending approvals",
        "Active loans",
        "Inter-lab transfers",
        "Live stock overview",
        "Audit logs",
    ],
    on_change="rerun",
)

all_requests = load_all_requests()

if tab_pending.open:
    with tab_pending:
        st.subheader("Student requests awaiting first-level approval")
        pending = all_requests[
            all_requests["status"].isin(["PENDING_INCHARGE", "PENDING"])
        ]
        if pending.empty:
            st.info("No requisitions awaiting in-charge endorsement.")
        else:
            stock = load_stock()
            for _, request in pending.iterrows():
                request_id = int(request["request_id"])
                items = json.loads(request["items_json"] or "[]")
                with st.expander(
                    f"Request #{request_id}: {request['student_name']} "
                    f"({request['roll_number']}) — {request['usage_type']}"
                ):
                    c_a, c_b = st.columns(2)
                    with c_a:
                        render_detail_rows(
                            [
                                ("Student", request["student_name"]),
                                ("Roll number", request["roll_number"]),
                                ("Mobile", request["phone"]),
                                ("Due date", request["return_due_date"]),
                            ]
                        )
                    with c_b:
                        render_detail_rows(
                            [
                                ("Faculty advisor", request["faculty_name"]),
                                ("Faculty emp ID", request["faculty_empid"]),
                                ("Faculty mobile", request["faculty_phone"]),
                                ("Usage scope", request["usage_type"]),
                            ]
                        )
                    render_detail_rows([("Purpose", request["purpose"])])

                    st.markdown("##### Requested stock availability")
                    checks = []
                    for item in items:
                        row = stock[stock["description"] == item["description"]]
                        balance = int(row["balance"].iloc[0]) if not row.empty else 0
                        shelf = str(row["shelf"].iloc[0]) if not row.empty else "Rack A"
                        checks.append(
                            {
                                "Component": item["description"],
                                "Location": shelf,
                                "Requested": item["quantity"],
                                "Available": balance,
                                "Status": "Available" if balance >= item["quantity"] else "Insufficient",
                            }
                        )
                    st.dataframe(pd.DataFrame(checks), hide_index=True)

                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button(
                            f"Approve #{request_id}",
                            key=f"ic_app_{request_id}",
                            icon=":material/check:",
                            width="stretch",
                        ):
                            update_request_status(
                                request_id,
                                "APPROVED_BY_INCHARGE",
                                INCHARGE_PROFILE["name"],
                                incharge=True,
                            )
                            st.success("Approved and forwarded to the lab assistant.")
                            st.rerun()
                    with b2:
                        if st.button(
                            f"Reject #{request_id}",
                            key=f"ic_rej_{request_id}",
                            icon=":material/close:",
                            width="stretch",
                        ):
                            update_request_status(
                                request_id,
                                "REJECTED_BY_INCHARGE",
                                INCHARGE_PROFILE["name"],
                                incharge=True,
                            )
                            st.warning(f"Request #{request_id} rejected.")
                            st.rerun()

        letter_requests = load_student_letter_requests()
        signed_letters = letter_requests[
            letter_requests["status"] == "PENDING_SIGNATURE"
        ]
        if not signed_letters.empty:
            st.markdown("#### Student component requests with letters")
            stock = load_stock()
            for _, letter in signed_letters.iterrows():
                uid = letter["uid"]
                with st.expander(
                    f"{uid}: {letter['student_name']} ({letter['roll_number']})"
                ):
                    render_detail_rows(
                        [
                            ("Purpose", letter["purpose_regarding"]),
                            ("Required from", letter["from_date"]),
                            ("Return on", letter["to_date"]),
                            ("Components", letter["items_summary"]),
                        ]
                    )
                    st.link_button(
                        "View / print letter",
                        f"/letter-print?uid={uid}",
                        icon=":material/print:",
                    )
                    default_scope = letter["usage_type"] or "INSIDE_LAB"
                    scope_index = 0 if default_scope == "INSIDE_LAB" else 1
                    scope = st.radio(
                        "Approve usage as",
                        ["INSIDE_LAB", "BORROW_OUTSIDE"],
                        index=scope_index,
                        key=f"ic_letter_scope_{uid}",
                        format_func=lambda value: (
                            "Inside lab use only"
                            if value == "INSIDE_LAB"
                            else "Borrow outside lab"
                        ),
                    )
                    checks = []
                    for item in json.loads(letter["items_json"] or "[]"):
                        row = stock[stock["description"] == item["description"]]
                        balance = int(row["balance"].iloc[0]) if not row.empty else 0
                        checks.append(
                            {
                                "Component": item["description"],
                                "Requested": item["quantity"],
                                "Available": balance,
                                "Status": (
                                    "Available"
                                    if balance >= item["quantity"]
                                    else "Insufficient"
                                ),
                            }
                        )
                    st.dataframe(pd.DataFrame(checks), hide_index=True)
                    approve_col, reject_col = st.columns(2)
                    with approve_col:
                        if st.button(
                            f"Approve {uid} → lab assistant",
                            key=f"ic_letter_approve_{uid}",
                            icon=":material/check:",
                            type="primary",
                            width="stretch",
                        ):
                            ok, message = approve_student_request_incharge(
                                uid, INCHARGE_PROFILE["name"], scope
                            )
                            if ok:
                                st.success(message)
                                st.rerun()
                            else:
                                st.error(message)
                    with reject_col:
                        if st.button(
                            f"Reject {uid}",
                            key=f"ic_letter_reject_{uid}",
                            icon=":material/close:",
                            width="stretch",
                        ):
                            ok, message = reject_student_request(
                                uid, INCHARGE_PROFILE["name"], "INCHARGE"
                            )
                            if ok:
                                st.warning(message)
                                st.rerun()
                            else:
                                st.error(message)

if tab_loans.open:
    with tab_loans:
        st.subheader("Currently issued hardware loans")
        loans = all_requests[all_requests["status"] == "ISSUED"]
        search = st.text_input(
            "Search active loans",
            placeholder="Student, roll number, phone, faculty, or component...",
            key="ic_loan_search",
        )
        shown = filter_records(loans, search)
        st.dataframe(
            shown,
            column_config={
                "request_id": "Request",
                "student_name": "Student",
                "roll_number": "Roll number",
                "items_summary": "Items",
                "usage_type": "Scope",
                "issued_date": "Issued",
                "return_due_date": "Due",
            },
            hide_index=True,
            key="ic_loans_table",
        )
        export = shown[[c for c in SAFE_REQUEST_COLUMNS if c in shown.columns]]
        download_csv(export, f"SMARTS_Lab_Active_Loans_{datetime.date.today()}.csv")

if tab_transfers.open:
    with tab_transfers:
        st.subheader("Inter-lab hardware movements")
        st.dataframe(load_transfers(), hide_index=True, key="ic_transfers_table")

if tab_stock.open:
    with tab_stock:
        st.subheader("Current SMARTS lab stock balances")
        st.dataframe(load_stock(), hide_index=True, key="ic_stock_table")

if tab_audit.open:
    with tab_audit:
        st.subheader("All historical requisitions")
        c1, c2, c3 = st.columns([2, 1, 1])
        with c1:
            history_search = st.text_input(
                "Search history", placeholder="Any keyword...", key="ic_history_search"
            )
            scopes = ["All scopes"] + sorted(
                all_requests["usage_type"].dropna().unique().tolist()
            )
            scope_filter = st.selectbox("Filter usage scope", scopes, key="ic_scope_filter")
        with c2:
            statuses = ["All statuses"] + sorted(
                all_requests["status"].dropna().unique().tolist()
            )
            status_filter = st.selectbox("Filter status", statuses, key="ic_status_filter")
        with c3:
            safe = all_requests[[c for c in SAFE_REQUEST_COLUMNS if c in all_requests.columns]]
            download_csv(safe, "SMARTS_Lab_Audit_Logs.csv")

        shown = all_requests
        if status_filter != "All statuses":
            shown = shown[shown["status"] == status_filter]
        if scope_filter != "All scopes":
            shown = shown[shown["usage_type"] == scope_filter]
        shown = filter_records(shown, history_search)
        shown = shown[[c for c in SAFE_REQUEST_COLUMNS if c in shown.columns]]
        st.dataframe(shown, hide_index=True, key="ic_audit_table")
