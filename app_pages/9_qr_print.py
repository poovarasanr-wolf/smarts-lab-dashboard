"""Printable QR poster for the lab notice board."""

import base64
import io

import streamlit as st

from qr import qr_png_bytes, student_request_url

url = student_request_url()
image = qr_png_bytes(url)
encoded = base64.b64encode(image).decode()

st.html(
    f"""
    <!doctype html><html><head><meta charset="utf-8">
    <style>
      body {{ font-family:"Segoe UI",Arial,sans-serif; text-align:center; color:#1F3A93; }}
      .no-print {{ margin:20px; }}
      button {{ background:#1F3A93; color:white; border:0; border-radius:6px;
                padding:10px 20px; font-size:15px; cursor:pointer; }}
      img {{ width:320px; height:320px; }}
      h1 {{ font-size:26px; margin-bottom:4px; }}
      p {{ font-size:15px; }}
      @media print {{
        .no-print {{ display:none; }}
        [data-testid="stSidebar"], header {{ display:none !important; }}
        body {{ margin:20mm; }}
      }}
    </style></head><body>
      <div class="no-print"><button onclick="window.print()">Print QR poster</button></div>
      <h1>SMARTS LAB — Student component request</h1>
      <p>Scan to submit a request and download your approval letter</p>
      <img src="data:image/png;base64,{encoded}" alt="Student request QR code">
      <p><b>{url}</b></p>
    </body></html>
    """,
    unsafe_allow_javascript=True,
)
