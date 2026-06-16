"""Chat view with streaming answers, citations and conversation history."""
from __future__ import annotations

from collections.abc import Iterator

import streamlit as st

from lib import api_client
from lib.api_client import ApiError, StreamEvent


def _load_history(token: str, conversation_id: str) -> None:
    try:
        conv = api_client.get_conversation(token, conversation_id)
    except ApiError as exc:
        st.error(f"Could not load conversation: {exc}")
        return
    st.session_state.messages = [
        {"role": m["role"], "content": m["content"], "citations": m.get("citations", [])}
        for m in conv.get("messages", [])
    ]
    st.session_state.conversation_id = conversation_id


def _render_citations(citations: list[dict]) -> None:
    if not citations:
        return
    with st.expander(f"📚 Sources ({len(citations)})"):
        for i, c in enumerate(citations, start=1):
            st.markdown(
                f"**[{i}] {c['document_filename']}** · chunk {c['chunk_index']} "
                f"· score {c['score']:.2f}"
            )
            st.caption(c["snippet"])


def _sidebar(token: str) -> None:
    st.sidebar.subheader("Conversations")
    if st.sidebar.button("➕ New conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.conversation_id = None
        st.rerun()
    try:
        conversations = api_client.list_conversations(token)
    except ApiError as exc:
        st.sidebar.error(str(exc))
        conversations = []
    for conv in conversations:
        if st.sidebar.button(conv["title"], key=f"conv-{conv['id']}", use_container_width=True):
            _load_history(token, conv["id"])
            st.rerun()


def _consume_stream(events: Iterator[StreamEvent]) -> tuple[str, list[dict], str | None]:
    """Render tokens live; return (full_answer, citations, conversation_id)."""
    citations: list[dict] = []
    conversation_id: str | None = st.session_state.get("conversation_id")
    placeholder = st.empty()
    parts: list[str] = []
    for event in events:
        if event.type == "meta":
            citations = event.data.get("citations", [])
            conversation_id = event.data.get("conversation_id")
        elif event.type == "token":
            parts.append(event.data.get("text", ""))
            placeholder.markdown("".join(parts) + "▌")
        elif event.type == "error":
            placeholder.error(event.data.get("message", "Streaming error"))
        elif event.type == "done":
            break
    answer = "".join(parts)
    placeholder.markdown(answer)
    return answer, citations, conversation_id


def render() -> None:
    token = st.session_state.token
    st.title("💬 Ask IT Support")
    _sidebar(token)

    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("conversation_id", None)

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            _render_citations(msg.get("citations", []))

    question = st.chat_input("Ask a question about IT policies, troubleshooting, SOPs…")
    if not question:
        return

    st.session_state.messages.append({"role": "user", "content": question, "citations": []})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        try:
            events = api_client.stream_chat(
                token, question, st.session_state.conversation_id
            )
            answer, citations, conversation_id = _consume_stream(events)
            _render_citations(citations)
        except ApiError as exc:
            st.error(f"Request failed: {exc}")
            return

    st.session_state.conversation_id = conversation_id
    st.session_state.messages.append(
        {"role": "assistant", "content": answer, "citations": citations}
    )
