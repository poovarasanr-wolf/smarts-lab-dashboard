"""Portal 5: lab assistant control center (second-level issue, returns, master stock)."""

import io
import json

import pandas as pd
import streamlit as st

from auth import is_logged_in, render_login
from config import ASSISTANT_PROFILE, SAFE_REQUEST_COLUMNS
from db import (
    add_stock_item,
    integrity_issues,
    issue_request,
    load_all_requests,
    load_stock,
    load_transfers,
    receive_transfer,
    return_request,
    update_request_status,
    update_stock_item,
)
from ui import render_detail_rows, render_profile_card

if not is_logged_in("ASSISTANT"):
    render_login(
        role="ASSISTANT",
        secret_key="assistant_pin",
        title="Lab assistant login",
        caption="Level 2 verification, physical issue, returns and master stock management.",
        authorized_name=ASSISTANT_PROFILE["name"],
    )
    st.stop()

st.title(f"{ASSISTANT_PROFILE['name']} — lab control center")
render_profile_card(ASSISTANT_PROFILE, "Lab assistant in-charge")


def filter_records(df: pd.DataFrame, query: str) -> pd.DataFrame:
    if df.empty or not query.strip():
        return df
    needle = query.strip().lower()
    mask = pd.Series(False, index=df.index)
    for column in (
        "student_name",
        "roll_number",
        "phone",
        "faculty_name",
        "items_summary",
        "request_id",
    ):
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


all_requests = load_all_requests()
stock = load_stock()

tab_issue, tab_loans, tab_master, tab_transfers, tab_logs = st.tabs(
    [
        "Pending Approvals",
        "Active loans & check-in",
        "Inventory master control",
        "Inter-lab check-in",
        "Historical logs",
    ],
    on_change="rerun",
)

if tab_issue.open:
    with tab_issue:
        st.subheader("Requisitions approved")
        approved = all_requests[all_requests["status"] == "APPROVED_BY_INCHARGE"]
        if approved.empty:
            st.info("No approved requests waiting for checkout.")
        else:
            for _, request in approved.iterrows():
                request_id = int(request["request_id"])
                items = json.loads(request["items_json"] or "[]")
                with st.expander(
                    f"Request #{request_id}: {request['student_name']} "
                    f"({request['roll_number']}) — {request['usage_type']}"
                ):
                    render_detail_rows(
                        [
                            ("Student", request["student_name"]),
                            ("Roll number", request["roll_number"]),
                            ("Mobile", request["phone"]),
                            ("Faculty advisor", request["faculty_name"]),
                            ("Due date", request["return_due_date"]),
                        ]
                    )
                    can_fulfill = True
                    checks = []
                    for item in items:
                        row = stock[stock["description"] == item["description"]]
                        balance = int(row["balance"].iloc[0]) if not row.empty else 0
                        shelf = str(row["shelf"].iloc[0]) if not row.empty else "Rack A"
                        enough = balance >= item["quantity"]
                        can_fulfill &= enough
                        checks.append(
                            {
                                "Component": item["description"],
                                "Location": shelf,
                                "Requested": item["quantity"],
                                "Available": balance,
                                "Status": "Available" if enough else "Insufficient",
                            }
                        )
                    st.dataframe(pd.DataFrame(checks), hide_index=True)

                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button(
                            f"Approve and issue #{request_id}",
                            key=f"app_{request_id}",
                            disabled=not can_fulfill,
                            icon=":material/check:",
                            width="stretch",
                        ):
                            ok, message = issue_request(
                                request_id, items, ASSISTANT_PROFILE["name"]
                            )
                            if not ok:
                                st.error(message)
                            else:
                                st.success(f"Request #{request_id} issued.")
                                st.rerun()
                    with b2:
                        if st.button(
                            f"Cancel #{request_id}",
                            key=f"rej_{request_id}",
                            icon=":material/close:",
                            width="stretch",
                        ):
                            update_request_status(
                                request_id,
                                "REJECTED_BY_ASSISTANT",
                                ASSISTANT_PROFILE["name"],
                            )
                            st.warning(f"Request #{request_id} cancelled.")
                            st.rerun()

if tab_loans.open:
    with tab_loans:
        st.subheader("Active loans & hardware return check-in")
        active = all_requests[all_requests["status"] == "ISSUED"]
        search = st.text_input(
            "Search active loans",
            placeholder="Student, roll number, phone, faculty, or component...",
            key="ast_loan_search",
        )
        shown = filter_records(active, search)
        export = shown[[c for c in SAFE_REQUEST_COLUMNS if c in shown.columns]]
        download_csv(export, f"SMARTS_Lab_Active_Loans.csv")

        if shown.empty:
            st.info("No matching active loans found.")
        else:
            for _, request in shown.iterrows():
                request_id = int(request["request_id"])
                items = json.loads(request["items_json"] or "[]")
                with st.expander(
                    f"Loan #{request_id}: {request['student_name']} "
                    f"({request['roll_number']}) — Due: {request['return_due_date']}"
                ):
                    render_detail_rows(
                        [
                            ("Student", request["student_name"]),
                            ("Roll number", request["roll_number"]),
                            ("Mobile", request["phone"]),
                            ("Faculty advisor", request["faculty_name"]),
                        ]
                    )
                    damage_map: dict[str, int] = {}
                    for index, item in enumerate(items):
                        c1, c2 = st.columns([3, 1])
                        with c1:
                            st.markdown(f"**{item['description']}** (issued: `{item['quantity']}`)")
                        with c2:
                            damage_map[item["description"]] = st.number_input(
                                "Damaged qty",
                                min_value=0,
                                max_value=int(item["quantity"]),
                                value=0,
                                key=f"dmg_{request_id}_{index}",
                            )
                    if st.button(
                        f"Receive return #{request_id}",
                        key=f"ret_{request_id}",
                        width="stretch",
                    ):
                        ok, message = return_request(
                            request_id, damage_map, ASSISTANT_PROFILE["name"]
                        )
                        if not ok:
                            st.error(message)
                        else:
                            st.success(f"Loan #{request_id} closed.")
                            st.rerun()

if tab_master.open:
    with tab_master:
        st.subheader("Inventory master stock management")
        issues = integrity_issues()
        if not issues.empty:
            st.warning("Stock balance inconsistencies detected; review these rows.")
            st.dataframe(issues, hide_index=True)

        sub_view, sub_edit, sub_add = st.tabs(
            ["Master hardware inventory", "Modify component", "Add new component"],
            on_change="rerun",
        )

        if sub_view.open:
            with sub_view:
                master_search = st.text_input(
                    "Filter master list", placeholder="e.g. Jetson, Uno, Bin..."
                )
                view = stock.copy()
                if master_search.strip():
                    needle = master_search.strip().lower()
                    view = view[
                        view["description"].str.lower().str.contains(needle, regex=False)
                        | view["item_code"].str.lower().str.contains(needle, regex=False)
                        | view["shelf"].str.lower().str.contains(needle, regex=False)
                    ]
                st.dataframe(view, hide_index=True, key="master_stock_table")

        if sub_edit.open:
            with sub_edit:
                chosen = st.selectbox("Select component to modify", stock["description"].tolist())
                item_data = stock[stock["description"] == chosen].iloc[0]
                with st.form("modify_stock_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        edit_code = st.text_input("Item code", value=str(item_data["item_code"])).strip().upper()
                        edit_desc = st.text_input("Hardware description", value=str(item_data["description"])).strip()
                        edit_cat = st.text_input("Category", value=str(item_data["category"])).strip()
                        edit_shelf = st.text_input("Shelf / bin location", value=str(item_data["shelf"])).strip()
                    with c2:
                        curr_issued = int(item_data["issued"])
                        curr_damage = int(item_data["damage"])
                        edit_total = st.number_input(
                            "Total procured units",
                            min_value=curr_issued + curr_damage,
                            value=int(item_data["total_count"]),
                            step=1,
                        )
                        edit_damage = st.number_input(
                            "Damaged units", min_value=0, value=curr_damage, step=1
                        )
                        edit_min = st.number_input(
                            "Low stock threshold",
                            min_value=1,
                            value=int(item_data["min_threshold"]),
                            step=1,
                        )
                        st.info(
                            f"Issued: **{curr_issued}** | Available: "
                            f"**{max(0, int(edit_total) - curr_issued - int(edit_damage))}**"
                        )
                    if st.form_submit_button("Save changes", width="stretch"):
                        ok, message = update_stock_item(
                            int(item_data["id"]),
                            edit_code,
                            edit_desc,
                            edit_cat,
                            edit_shelf,
                            int(edit_total),
                            int(edit_damage),
                            int(edit_min),
                        )
                        if not ok:
                            st.error(message)
                        else:
                            st.success("Component updated.")
                            st.rerun()

        if sub_add.open:
            with sub_add:
                with st.form("add_component_form"):
                    c1, c2 = st.columns(2)
                    with c1:
                        new_code = st.text_input("Item code", placeholder="e.g. SM-26").strip().upper()
                        new_name = st.text_input("Hardware name", placeholder="e.g. Jetson Orin Nano").strip()
                        new_cat = st.text_input("Category", placeholder="AI & SBCs").strip()
                    with c2:
                        new_shelf = st.text_input("Shelf / rack", placeholder="Shelf A-5").strip()
                        new_total = st.number_input("Total procured units", min_value=1, value=5, step=1)
                        new_threshold = st.number_input("Low stock threshold", min_value=1, value=2, step=1)
                    if st.form_submit_button("Add component", width="stretch"):
                        if not new_name or not new_code:
                            st.error("Item code and name are required.")
                        else:
                            ok, message = add_stock_item(
                                new_code,
                                new_name,
                                new_cat or "Hardware Kit",
                                new_shelf or "Rack A",
                                int(new_total),
                                int(new_threshold),
                            )
                            if not ok:
                                st.error(message)
                            else:
                                st.success(f"Added '{new_name}'.")
                                st.rerun()

if tab_transfers.open:
    with tab_transfers:
        st.subheader("Inter-lab transfer check-in")
        active_transfers = load_transfers("DISPATCHED")
        if active_transfers.empty:
            st.info("No active external transfers originating from SMARTS lab.")
        else:
            for _, transfer in active_transfers.iterrows():
                transfer_id = int(transfer["transfer_id"])
                with st.expander(
                    f"Transfer #{transfer_id}: {transfer['description']} "
                    f"(x{transfer['quantity']}) at {transfer['target_lab']}"
                ):
                    damage = st.number_input(
                        "Damaged qty on return",
                        min_value=0,
                        max_value=int(transfer["quantity"]),
                        value=0,
                        key=f"ast_trf_damage_{transfer_id}",
                    )
                    if st.button(
                        f"Confirm received back #{transfer_id}",
                        key=f"ast_close_trf_{transfer_id}",
                        width="stretch",
                    ):
                        ok, message = receive_transfer(transfer_id, damage)
                        if not ok:
                            st.error(message)
                        else:
                            st.success(f"Transfer #{transfer_id} received back.")
                            st.rerun()

if tab_logs.open:
    with tab_logs:
        st.subheader("Historical requisition logs")
        c1, c2, c3 = st.columns([2, 1, 1])
        with c1:
            history_search = st.text_input(
                "Search history", placeholder="Any keyword...", key="ast_history_search"
            )
            scopes = ["All scopes"] + sorted(
                all_requests["usage_type"].dropna().unique().tolist()
            )
            scope_filter = st.selectbox("Filter usage scope", scopes, key="ast_scope_filter")
        with c2:
            statuses = ["All statuses"] + sorted(
                all_requests["status"].dropna().unique().tolist()
            )
            status_filter = st.selectbox("Filter status", statuses, key="ast_status_filter")
        with c3:
            safe = all_requests[[c for c in SAFE_REQUEST_COLUMNS if c in all_requests.columns]]
            download_csv(safe, "SMARTS_Lab_Requisition_History.csv")

        shown = all_requests
        if status_filter != "All statuses":
            shown = shown[shown["status"] == status_filter]
        if scope_filter != "All scopes":
            shown = shown[shown["usage_type"] == scope_filter]
        shown = filter_records(shown, history_search)
        shown = shown[[c for c in SAFE_REQUEST_COLUMNS if c in shown.columns]]
        st.dataframe(shown, hide_index=True, key="ast_audit_table")
