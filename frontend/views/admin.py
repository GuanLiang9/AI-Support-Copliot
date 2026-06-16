"""Admin dashboard view: metrics, top questions, users and audit log."""
from __future__ import annotations

import streamlit as st

from lib import api_client
from lib.api_client import ApiError


def render() -> None:
    token = st.session_state.token
    st.title("📊 Admin Dashboard")

    try:
        stats = api_client.dashboard(token)
    except ApiError as exc:
        st.error(str(exc))
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Documents", stats["total_documents"], f"{stats['indexed_documents']} indexed")
    c2.metric("Users", stats["total_users"])
    c3.metric("Conversations", stats["total_conversations"])
    c4.metric("Questions", stats["total_questions"])

    st.subheader("🔥 Most frequently asked questions")
    top = stats.get("top_questions", [])
    if top:
        st.dataframe(
            [{"Question": t["question"], "Count": t["count"]} for t in top],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No questions asked yet.")

    tab_users, tab_audit = st.tabs(["👥 Users", "📜 Audit log"])

    with tab_users:
        with st.expander("➕ Create user"):
            with st.form("create_user"):
                email = st.text_input("Email")
                name = st.text_input("Full name")
                pw = st.text_input("Password", type="password")
                role = st.selectbox("Role", ["user", "admin"])
                if st.form_submit_button("Create") and email and pw:
                    try:
                        api_client.create_user(token, email, name, pw, role)
                        st.success(f"Created {email}")
                    except ApiError as exc:
                        st.error(str(exc))
        try:
            users = api_client.list_users(token)
            st.dataframe(
                [
                    {
                        "Email": u["email"],
                        "Name": u["full_name"],
                        "Role": u["role"],
                        "Active": u["is_active"],
                    }
                    for u in users
                ],
                use_container_width=True,
                hide_index=True,
            )
        except ApiError as exc:
            st.error(str(exc))

    with tab_audit:
        try:
            logs = api_client.audit_logs(token, limit=200)
            st.dataframe(
                [
                    {
                        "Time": log["created_at"],
                        "Actor": log["actor_email"],
                        "Action": log["action"],
                        "Resource": log["resource_type"],
                    }
                    for log in logs
                ],
                use_container_width=True,
                hide_index=True,
            )
        except ApiError as exc:
            st.error(str(exc))
