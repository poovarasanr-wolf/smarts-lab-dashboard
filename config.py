"""Shared configuration and non-sensitive public constants.

Administrator identities are optional and are read from the (gitignored)
`.streamlit/secrets.toml` file. A fresh clone therefore contains no real
names or contact details; it falls back to generic role labels. Access PINs
are never stored in source code.
"""

from pathlib import Path

import streamlit as st

PROJECT_DIR = Path(__file__).resolve().parent

DB_PATH = str(PROJECT_DIR / "smarts_lab_system.db")
LOGO_PATH = PROJECT_DIR / "logo.png"
VIT_LOGO_PATH = PROJECT_DIR / "vit_logo.png"
LETTER_LOGO_PATH = VIT_LOGO_PATH  # template's vit-chennai-logo.png

LOCAL_IP_FALLBACK = "172.16.9.77"
LOCAL_PORT = 1111
STUDENT_REQUEST_PATH = "student-request"
TRACK_REQUEST_PATH = "track-request"
LETTER_PRINT_PATH = "letter-print"
QR_PRINT_PATH = "qr-print"

LAB_NAME = (
    "Strategic Machine Automation and Robotic Technology Solutions Lab "
    "[SMARTS] AB3-311"
)


def _secret(section: str, key: str, default: str = "") -> str:
    """Return an optional secret value, or a safe default when unavailable."""
    try:
        value = st.secrets.get(section, {}).get(key, "")
    except Exception:
        value = ""
    return str(value).strip() if value else default


# Public directory information only. Real identities stay in secrets.toml.
INCHARGE_PROFILE = {
    "name": _secret("profile", "incharge_name", "Lab In-Charge"),
    "empid": _secret("profile", "incharge_empid", ""),
    "email": _secret("profile", "incharge_email", ""),
    "phone": _secret("profile", "incharge_phone", ""),
    "role": "Lab In-Charge (1st Level Approver)",
    "lab": "SMARTS LAB (AB3-311)",
}

ASSISTANT_PROFILE = {
    "name": _secret("profile", "assistant_name", "Lab Assistant"),
    "empid": _secret("profile", "assistant_empid", ""),
    "email": _secret("profile", "assistant_email", ""),
    "phone": _secret("profile", "assistant_phone", ""),
    "role": "Lab Assistant / In-Charge",
    "lab": "SMARTS LAB (AB3-311)",
}

TARGET_LABS = [
    "CPS LAB (AB3-310)",
    "RMS PRO LAB (AB3-410)",
    "PROGRAMMING LAB - 5 (AB3-302)",
    "PROGRAMMING LAB - 6 (AB3-402)",
    "PROGRAMMING LAB - 7 (AB3-412)",
    "Robotics & Automation Research Lab",
    "IoT System Design Lab",
]

# Columns safe to display/export in shared audit views.
SAFE_REQUEST_COLUMNS = [
    "request_id",
    "student_name",
    "roll_number",
    "faculty_name",
    "items_summary",
    "usage_type",
    "status",
    "request_date",
    "incharge_action_date",
    "issued_date",
    "return_date",
    "damage_on_return",
]
