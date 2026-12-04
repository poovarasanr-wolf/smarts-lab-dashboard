"""PIN-based role authentication using st.secrets."""

import streamlit as st

from config import LAB_NAME


def is_logged_in(role: str) -> bool:
    return st.session_state.get("auth_role") == role


def render_login(
    *,
    role: str,
    secret_key: str,
    title: str,
    caption: str,
    authorized_name: str,
) -> None:
    """Show a login form; reruns with auth_role set on success."""
    st.title(title)
    st.caption(caption)

    with st.form(f"{role.lower()}_login_form"):
        st.info(f"Authorized user: **{authorized_name}** ({LAB_NAME})")
        entered_pin = st.text_input(
            "Enter 10-digit Access PIN",
            type="password",
            placeholder="ENTER PIN",
        )
        if st.form_submit_button("Log in", width="stretch"):
            if entered_pin.strip() == st.secrets["auth"][secret_key]:
                st.session_state.auth_role = role
                st.success(f"Welcome, {authorized_name}!")
                st.rerun()
            else:
                st.error("Invalid Access PIN. Access denied.")
