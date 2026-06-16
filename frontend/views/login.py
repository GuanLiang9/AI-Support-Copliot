"""Login view."""
from __future__ import annotations

import streamlit as st

from lib import api_client
from lib.api_client import ApiError


def render() -> None:
    st.title("🛠️ AI IT Support Copilot")
    st.caption("Sign in to ask questions grounded in your company's IT documentation.")

    with st.form("login_form"):
        email = st.text_input("Email", value="", autocomplete="username")
        password = st.text_input("Password", type="password", autocomplete="current-password")
        submitted = st.form_submit_button("Sign in", use_container_width=True)

    if submitted:
        if not email or not password:
            st.warning("Please enter both email and password.")
            return
        try:
            token = api_client.login(email, password)
            profile = api_client.me(token)
        except ApiError as exc:
            st.error(f"Login failed: {exc}")
            return
        st.session_state.token = token
        st.session_state.user = profile
        st.rerun()
