"""Portal 1: live stock catalog, KPIs, contacts, exports, and analytics."""

import datetime
import io

import plotly.express as px
import streamlit as st

from config import ASSISTANT_PROFILE, INCHARGE_PROFILE
from db import load_stock
from qr import qr_png_bytes, student_request_url
from ui import logo_base64, render_detail_rows

encoded_logo = logo_base64()
if encoded_logo:
    st.html(
        f"""
        <div style="display:flex; align-items:center; gap:14px; margin-bottom:2px;">
            <img src="data:image/png;base64,{encoded_logo}"
                 style="width:56px; height:auto; border-radius:8px; object-fit:contain;"
                 alt="SMARTS Lab logo">
            <div style="font-size:1.6rem; font-weight:900; letter-spacing:-0.5px;">
                <span style="color:#1F3A93;">SMARTS LAB</span>
                <span style="color:#10b981; font-weight:600; opacity:0.75;
                             font-size:1.1rem; letter-spacing:normal;">
                    — Live stock & availability catalog
                </span>
            </div>
        </div>
        """
    )

caption_color = "#A9C4FF" if st.context.theme.type == "dark" else "#1F3A93"
st.html(
    f"""
    <div style="color:{caption_color}; font-size:0.86rem; font-weight:600;
                line-height:1.5; margin-bottom:10px;">
        Strategic Machine Automation and Robotic Technology Solutions Lab [SMARTS] AB3-311<br>
        School of Computer Science and Engineering
    </div>
    """
)

with st.expander("Student components request / Track request", expanded=True):
    st.html(
        """
        <div style="background:rgba(31,58,147,0.10);border:1px solid #1F3A93;
                    border-radius:8px;padding:10px 14px;margin-bottom:10px;
                    font-weight:700;color:#1F3A93;">
            Scan this QR to submit a student component request or track a request
        </div>
        """
    )
    qr_url = student_request_url()
    st.caption(qr_url)
    qr_image = qr_png_bytes(qr_url)
    qr_image_col, qr_action_col = st.columns([1, 3])
    with qr_image_col:
        st.image(qr_image, width=200)
    with qr_action_col:
        st.markdown("##### Submit on this device")
        st.caption("Open the student form directly without scanning.")
        st.link_button(
            "Open student components request",
            "/student-request",
            icon=":material/open_in_new:",
            type="primary",
            key="qr_open_request",
            width="stretch",
        )
    qr_col1, qr_col2 = st.columns(2)
    with qr_col1:
        st.download_button(
            "Download QR",
            data=qr_image,
            file_name="SMARTS_student_request_QR.png",
            mime="image/png",
            icon=":material/download:",
            type="primary",
            key="qr_download",
            width="stretch",
        )
    with qr_col2:
        st.link_button(
            "Print QR poster",
            "/qr-print",
            icon=":material/print:",
            type="primary",
            key="qr_print",
            width="stretch",
        )
    st.link_button(
        "Track / re-download letter",
        "/track-request",
        icon=":material/search:",
        type="primary",
        key="qr_track",
        width="stretch",
    )


@st.fragment(run_every="30s")
def live_metrics() -> None:
    """Auto-refreshing KPI strip; does not rerun the whole page."""
    stock = load_stock()
    if stock.empty:
        st.info("No stock records yet. Add components from the Assistant portal.")
        return
    total_procured = int(stock["total_count"].sum())
    total_issued = int(stock["issued"].sum())
    total_damaged = int(stock["damage"].sum())
    total_balance = int(stock["balance"].sum())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total allocated stock", f"{total_procured:,}")
    loan_pct = round((total_issued / max(1, total_procured)) * 100, 1)
    c2.metric("Total issued", f"{total_issued:,}", delta=f"{loan_pct}% issued")
    c3.metric("Damaged items", f"{total_damaged:,}")
    c4.metric("Available balance", f"{total_balance:,}")


live_metrics()

with st.expander("SMARTS lab — contact details & faculty directory", expanded=True):
    c_ic, c_ast = st.columns(2)
    with c_ic:
        with st.container(border=True):
            st.markdown(f"**Lab in-charge**  \n{INCHARGE_PROFILE['name']}")
            render_detail_rows(
                [
                    ("Employee ID", INCHARGE_PROFILE["empid"]),
                    ("Mobile number", INCHARGE_PROFILE["phone"]),
                    ("Email address", INCHARGE_PROFILE["email"]),
                ]
            )
    with c_ast:
        with st.container(border=True):
            st.markdown(f"**Lab assistant**  \n{ASSISTANT_PROFILE['name']}")
            render_detail_rows(
                [
                    ("Employee ID", ASSISTANT_PROFILE["empid"]),
                    ("Mobile number", ASSISTANT_PROFILE["phone"]),
                    ("Email address", ASSISTANT_PROFILE["email"]),
                ]
            )

stock = load_stock()
f_c1, f_c2, f_c3 = st.columns([2, 1, 1])
with f_c1:
    search_q = st.text_input(
        "Search component, code, or shelf",
        placeholder="e.g. Jetson, Camera, LIDAR...",
    )
with f_c2:
    categories = ["All categories"] + sorted(stock["category"].dropna().unique().tolist())
    sel_cat = st.selectbox("Filter category", categories)
with f_c3:
    status_filter = st.selectbox(
        "Availability",
        ["All items", "In stock only (>0)", "Low stock alert (≤ min)", "Out of stock (0)"],
    )

filtered = stock.copy()
if search_q.strip():
    query = search_q.strip().lower()
    filtered = filtered[
        filtered["description"].str.lower().str.contains(query, regex=False)
        | filtered["item_code"].str.lower().str.contains(query, regex=False)
        | filtered["shelf"].str.lower().str.contains(query, regex=False)
    ]
if sel_cat != "All categories":
    filtered = filtered[filtered["category"] == sel_cat]
if status_filter == "In stock only (>0)":
    filtered = filtered[filtered["balance"] > 0]
elif status_filter == "Low stock alert (≤ min)":
    filtered = filtered[
        (filtered["balance"] <= filtered["min_threshold"]) & (filtered["balance"] > 0)
    ]
elif status_filter == "Out of stock (0)":
    filtered = filtered[filtered["balance"] == 0]

tab_inventory, tab_analytics = st.tabs(
    ["Hardware inventory table", "Utilization analytics"], on_change="rerun"
)

if tab_inventory.open:
    with tab_inventory:
        st.subheader(f"Total listed items: {len(filtered)}")
        csv_buffer = io.StringIO()
        filtered.to_csv(csv_buffer, index=False)
        st.download_button(
            "Download CSV report",
            data=csv_buffer.getvalue(),
            file_name=f"SMARTS_Lab_Stock_{datetime.date.today()}.csv",
            mime="text/csv",
            icon=":material/download:",
            width="stretch",
        )
        st.dataframe(
            filtered,
            column_config={
                "id": "S/No",
                "item_code": "Code",
                "description": "Description of hardware",
                "category": "Category",
                "shelf": "Shelf / location",
                "total_count": "Total qty",
                "issued": "Issued qty",
                "damage": "Damage qty",
                "balance": st.column_config.ProgressColumn(
                    "Balance qty",
                    help="Live units available inside SMARTS Lab",
                    format="%d",
                    min_value=0,
                    max_value=int(stock["total_count"].max()) if not stock.empty else 50,
                ),
                "min_threshold": "Min alert",
            },
            hide_index=True,
            key="stock_catalog_table",
        )

if tab_analytics.open:
    with tab_analytics:
        if not stock.empty:
            a_c1, a_c2 = st.columns(2)
            with a_c1:
                category_summary = (
                    stock.groupby("category")[["balance", "issued", "damage"]]
                    .sum()
                    .reset_index()
                )
                fig_category = px.bar(
                    category_summary,
                    x="category",
                    y=["balance", "issued", "damage"],
                    title="Stock distribution across categories",
                    barmode="stack",
                    color_discrete_map={
                        "balance": "#10b981",
                        "issued": "#3b82f6",
                        "damage": "#ef4444",
                    },
                )
                fig_category.update_layout(xaxis_tickangle=-25)
                st.plotly_chart(fig_category)
            with a_c2:
                top_items = stock.sort_values(by="total_count", ascending=False).head(8)
                fig_top = px.bar(
                    top_items,
                    x="total_count",
                    y="description",
                    orientation="h",
                    title="Highest volume hardware kits",
                    color="total_count",
                    color_continuous_scale="Teal",
                )
                st.plotly_chart(fig_top)
