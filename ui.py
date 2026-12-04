"""Shared UI helpers: branding, identity cards, and detail rows."""

import base64
import html

import streamlit as st

from config import LOGO_PATH, VIT_LOGO_PATH
from db import find_student_requests
from letter import build_letter_pdf


@st.cache_data(show_spinner=False)
def _encode_image(path) -> str | None:
    if path.is_file():
        with open(path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode()
    return None


def logo_base64() -> str | None:
    return _encode_image(LOGO_PATH)


def vit_logo_base64() -> str | None:
    return _encode_image(VIT_LOGO_PATH)


def _is_dark() -> bool:
    try:
        return st.context.theme.type == "dark"
    except Exception:
        return False


def render_institution_header() -> None:
    """Centered VIT seal + VIT CHENNAI wordmark, using the sidebar brand pattern."""
    dark = _is_dark()
    title_color = "#A9C4FF" if dark else "#1F3A93"
    subtitle_color = "#D7E3FF" if dark else "#4B5B93"
    line_color = "rgba(169,196,255,0.35)" if dark else "rgba(31,58,147,0.28)"
    encoded = vit_logo_base64()

    if not encoded:
        st.markdown("### VIT CHENNAI")
        st.caption("SMARTS LAB • AB3-311")
        return

    st.html(
        f"""
        <div style="display:flex;justify-content:center;width:100%;padding:8px 0 12px;">
            <div style="display:flex;align-items:center;gap:16px;
                        width:max-content;margin:0 auto;">
                <img src="data:image/png;base64,{encoded}"
                     style="width:72px;height:auto;border-radius:6px;object-fit:contain;"
                     alt="VIT logo">
                <div style="text-align:center;">
                    <div style="margin:0;font-size:1.7rem;font-weight:800;
                                letter-spacing:0.14em;line-height:1.1;color:{title_color};">
                        VIT CHENNAI
                    </div>
                    <div style="margin:0;font-size:0.82rem;font-weight:600;
                                letter-spacing:0.06em;color:{subtitle_color};">
                        SMARTS LAB • AB3-311
                    </div>
                </div>
            </div>
        </div>
        <div style="border-top:1px solid {line_color};margin:0 0 14px;"></div>
        """
    )


def render_brand(title: str = "SMARTS LAB", subtitle: str = "AB3-311 • Robotics & IoT") -> None:
    """Sidebar brand block."""
    encoded = logo_base64()
    if not encoded:
        st.markdown(f"### {title}")
        st.caption(subtitle)
        return

    st.html(
        f"""
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:6px;">
            <img src="data:image/png;base64,{encoded}"
                 style="width:58px;height:auto;border-radius:6px;object-fit:contain;"
                 alt="SMARTS Lab logo">
            <div>
                <div style="margin:0;font-size:1.85rem;font-weight:900;color:#10b981;
                            line-height:1.05;letter-spacing:-0.5px;">{html.escape(title)}</div>
                <div style="margin:0;opacity:0.85;font-size:0.8rem;font-weight:600;">{html.escape(subtitle)}</div>
            </div>
        </div>
        """
    )


def render_profile_card(profile: dict, role_label: str) -> None:
    """High-contrast identity card for the lab in-charge / lab assistant."""
    dark = _is_dark()
    card_bg = "rgba(140,165,240,0.10)" if dark else "#F4F6FC"
    border = "rgba(150,175,240,0.40)" if dark else "#C9D2EE"
    heading = "#DCE7FF" if dark else "#1F3A93"
    label = "#9DB6FF" if dark else "#4B5B93"
    value = "#FFFFFF" if dark else "#111827"

    def field(label_text: str, value_text: str) -> str:
        return (
            '<div style="min-width:150px;">'
            f'<div style="font-size:0.7rem;font-weight:700;letter-spacing:0.09em;'
            f'text-transform:uppercase;color:{label};margin-bottom:3px;">{html.escape(label_text)}</div>'
            f'<div style="font-family:ui-monospace,SFMono-Regular,Consolas,monospace;'
            f'font-size:1.02rem;font-weight:700;letter-spacing:0.05em;color:{value};">'
            f'{html.escape(str(value_text))}</div>'
            "</div>"
        )

    st.html(
        f"""
        <div style="background:{card_bg};border:1px solid {border};border-radius:12px;
                    padding:14px 18px;margin:2px 0 16px;">
            <div style="font-size:0.72rem;font-weight:800;letter-spacing:0.12em;
                        text-transform:uppercase;color:{label};margin-bottom:5px;">
                {html.escape(role_label)}
            </div>
            <div style="font-size:1.28rem;font-weight:800;color:{heading};margin-bottom:11px;">
                {html.escape(profile['name'])}
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:12px 28px;">
                {field('Employee ID', profile['empid'])}
                {field('Mobile number', profile['phone'])}
                {field('Email address', profile['email'])}
            </div>
        </div>
        """
    )


def render_detail_rows(rows: list[tuple[str, object]]) -> None:
    """Readable label/value rows for request and loan details."""
    dark = _is_dark()
    label = "#9DB6FF" if dark else "#4B5B93"
    value = "#FFFFFF" if dark else "#111827"

    parts = []
    for label_text, value_text in rows:
        parts.append(
            '<div style="display:flex;gap:10px;align-items:baseline;margin:0 0 7px;">'
            f'<div style="min-width:130px;font-size:0.74rem;font-weight:700;'
            f'letter-spacing:0.07em;text-transform:uppercase;color:{label};">'
            f"{html.escape(label_text)}</div>"
            f'<div style="font-family:ui-monospace,SFMono-Regular,Consolas,monospace;'
            f'font-size:0.98rem;font-weight:650;letter-spacing:0.03em;color:{value};'
            f'word-break:break-word;">{html.escape(str(value_text))}</div>'
            "</div>"
        )

    st.html(f'<div style="margin:2px 0 12px;">{"".join(parts)}</div>')


def render_button_colors() -> None:
    """Apply distinct brand colors to the key call-to-action buttons."""
    st.html(
        """
        <style>
          .st-key-qr_download button,
          .st-key-student_submit button {
            background:#1F3A93 !important; color:#FFFFFF !important;
          }
          .st-key-qr_print button { background:#047857 !important; color:#FFFFFF !important; }
          .st-key-qr_track button,
          .st-key-qr_open_request button {
            background:#7C3AED !important; color:#FFFFFF !important;
          }
          .st-key-faculty_name input,
          .st-key-faculty_empid input,
          .st-key-faculty_mobile input,
          .st-key-faculty_school input,
          .st-key-student_name input,
          .st-key-student_roll input,
          .st-key-student_school input,
          .st-key-student_year input,
          .st-key-student_email input,
          .st-key-student_phone input {
            font-size:1.18rem !important; font-weight:700 !important;
          }
          .st-key-faculty_name label,
          .st-key-faculty_empid label,
          .st-key-faculty_mobile label,
          .st-key-faculty_school label,
          .st-key-student_name label,
          .st-key-student_roll label,
          .st-key-student_school label,
          .st-key-student_year label,
          .st-key-student_email label,
          .st-key-student_phone label {
            font-size:1.05rem !important; font-weight:800 !important;
            color:#1F3A93 !important;
          }
        </style>
        """
    )


def render_student_lookup(prefix: str = "lookup") -> None:
    """Let a student re-download any of their letters before or after approval."""
    st.markdown("#### Download my letter")
    st.caption("Enter your register number, Request ID, or mobile number.")
    identifier = st.text_input(
        "Register number / Request ID / mobile number",
        key=f"{prefix}_identifier",
    )
    if not identifier.strip():
        return

    rows = find_student_requests(identifier)
    if rows.empty:
        st.info("No requests found for that number.")
        return

    for _, row in rows.iterrows():
        with st.container(border=True):
            st.markdown(
                f"**{row['uid']}** — {row['student_name']} ({row['roll_number']})"
            )
            st.caption(
                f"Status: **{row['status']}** • {row['from_date']} to {row['to_date']}"
            )
            st.download_button(
                "Download PDF",
                data=build_letter_pdf(dict(row)),
                file_name=f"{row['uid']}_request_letter.pdf",
                mime="application/pdf",
                icon=":material/download:",
                key=f"{prefix}_download_{row['uid']}",
            )
            st.link_button(
                "Print letter",
                f"/letter-print?uid={row['uid']}",
                icon=":material/print:",
                key=f"{prefix}_print_{row['uid']}",
            )
