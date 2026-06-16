"""Document management view (admins can upload/delete/reindex; users browse)."""
from __future__ import annotations

import streamlit as st

from lib import api_client
from lib.api_client import ApiError

_STATUS_ICON = {
    "pending": "⏳",
    "processing": "⚙️",
    "indexed": "✅",
    "failed": "❌",
}


def render() -> None:
    token = st.session_state.token
    is_admin = st.session_state.user["role"] == "admin"
    st.title("📁 Documents")

    if is_admin:
        with st.expander("⬆️ Upload a document", expanded=False):
            uploaded = st.file_uploader(
                "PDF, DOCX or TXT", type=["pdf", "docx", "txt"], accept_multiple_files=True
            )
            if uploaded and st.button("Upload & index", type="primary"):
                for f in uploaded:
                    try:
                        api_client.upload_document(token, f.name, f.getvalue(), f.type or "")
                        st.success(f"Uploaded {f.name} — indexing started.")
                    except ApiError as exc:
                        st.error(f"{f.name}: {exc}")
                st.rerun()

    try:
        data = api_client.list_documents(token)
    except ApiError as exc:
        st.error(str(exc))
        return

    items = data.get("items", [])
    st.caption(f"{data.get('total', 0)} document(s)")
    if not items:
        st.info("No documents yet." + (" Upload one above." if is_admin else ""))
        return

    for doc in items:
        icon = _STATUS_ICON.get(doc["status"], "•")
        with st.container(border=True):
            cols = st.columns([5, 2, 2, 2])
            cols[0].markdown(f"**{icon} {doc['filename']}**")
            cols[0].caption(
                f"{doc['status']} · {doc['chunk_count']} chunks · "
                f"{doc['size_bytes'] / 1024:.0f} KB"
            )
            if doc.get("error"):
                cols[0].error(doc["error"])
            if is_admin:
                if cols[2].button("Reindex", key=f"re-{doc['id']}"):
                    try:
                        api_client.reindex_document(token, doc["id"])
                        st.toast(f"Reindexing {doc['filename']}")
                        st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))
                if cols[3].button("Delete", key=f"del-{doc['id']}"):
                    try:
                        api_client.delete_document(token, doc["id"])
                        st.toast(f"Deleted {doc['filename']}")
                        st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))
