"""Printable letter view opened from the Download QR / confirmation pages."""

import streamlit as st

from db import get_student_request
from letter import render_letter_html

request_id = st.query_params.get("uid")
if not request_id:
    st.error("Missing Request ID in the URL. Open the link from your confirmation or tracking page.")
else:
    row = get_student_request(str(request_id))
    if row is None:
        st.error(f"No request found for ID {request_id}.")
    else:
        st.html(render_letter_html(dict(row)), unsafe_allow_javascript=True)
