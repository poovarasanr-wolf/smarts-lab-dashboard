"""Track an existing student letter request by register number, ID, or mobile."""

import streamlit as st

from ui import render_student_lookup

st.title("Download my request letter")
st.caption(
    "Enter your register number, Request ID, or mobile number to view and download "
    "your request letter at any stage — before or after approval."
)

render_student_lookup(prefix="track_page")
