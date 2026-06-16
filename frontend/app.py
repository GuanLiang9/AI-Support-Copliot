"""Streamlit entrypoint.

A single-page app with session-based auth and role-aware navigation. Keeping
routing here (rather than Streamlit's ``pages/`` directory) lets us gate every
view behind authentication and hide admin sections from regular users.
"""
from __future__ import annotations

import streamlit as st

from views import admin, chat, documents, login

st.set_page_config(
    page_title="AI IT Support Copilot",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _logout() -> None:
    for key in ("token", "user", "messages", "conversation_id"):
        st.session_state.pop(key, None)
    st.rerun()


def main() -> None:
    if "token" not in st.session_state:
        login.render()
        return

    user = st.session_state.user
    is_admin = user["role"] == "admin"

    with st.sidebar:
        st.markdown(f"**{user['full_name']}**")
        st.caption(f"{user['email']} · {user['role']}")
        pages = ["Chat", "Documents"] + (["Admin"] if is_admin else [])
        choice = st.radio("Navigate", pages, label_visibility="collapsed")
        st.divider()
        if st.button("Log out", use_container_width=True):
            _logout()

    if choice == "Chat":
        chat.render()
    elif choice == "Documents":
        documents.render()
    elif choice == "Admin" and is_admin:
        admin.render()


if __name__ == "__main__":
    main()
