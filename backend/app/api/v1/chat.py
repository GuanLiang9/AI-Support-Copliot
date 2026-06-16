"""Chat endpoints: streaming Q&A and conversation history."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, client_ip
from app.schemas.chat import ChatRequest, ConversationDetail, ConversationSummary
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/stream")
def chat_stream(
    payload: ChatRequest, current_user: CurrentUser, request: Request
) -> StreamingResponse:
    """Ask a question and stream the grounded answer as NDJSON.

    The response begins with a ``meta`` line (conversation id + citations),
    followed by ``token`` lines, and ends with ``done``.
    """
    service = ChatService()
    prepared = service.prepare(
        user_id=current_user.id,
        actor_email=current_user.email,
        question=payload.question,
        conversation_id=payload.conversation_id,
        ip_address=client_ip(request),
    )
    return StreamingResponse(
        service.stream(prepared),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(current_user: CurrentUser) -> list[ConversationSummary]:
    convs = ChatService().list_conversations(current_user.id)
    return [ConversationSummary.model_validate(c) for c in convs]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: uuid.UUID, current_user: CurrentUser) -> ConversationDetail:
    conv = ChatService().get_conversation(current_user.id, conversation_id)
    return ConversationDetail.model_validate(conv)
