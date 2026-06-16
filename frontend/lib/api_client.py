"""Typed HTTP client wrapping the backend REST API.

Centralizes auth headers, error handling and the NDJSON streaming protocol so
the Streamlit views stay declarative.
"""
from __future__ import annotations

import json
import os
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import requests

BACKEND_URL = os.getenv("BACKEND_API_URL", "http://localhost:8000")
API_PREFIX = "/api/v1"
TIMEOUT = 60


class ApiError(Exception):
    """Raised when the backend returns a non-2xx response."""


@dataclass(slots=True)
class StreamEvent:
    type: str  # "meta" | "token" | "done" | "error"
    data: dict[str, Any]


def _url(path: str) -> str:
    return f"{BACKEND_URL}{API_PREFIX}{path}"


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _raise_for(resp: requests.Response) -> None:
    if resp.ok:
        return
    try:
        detail = resp.json().get("error", {}).get("message") or resp.text
    except ValueError:
        detail = resp.text
    raise ApiError(detail or f"Request failed ({resp.status_code})")


# ----------------------------------------------------------------------- Auth
def login(email: str, password: str) -> str:
    resp = requests.post(
        _url("/auth/login"),
        data={"username": email, "password": password},
        timeout=TIMEOUT,
    )
    _raise_for(resp)
    return resp.json()["access_token"]


def me(token: str) -> dict[str, Any]:
    resp = requests.get(_url("/auth/me"), headers=_auth(token), timeout=TIMEOUT)
    _raise_for(resp)
    return resp.json()


# ------------------------------------------------------------------ Documents
def list_documents(token: str) -> dict[str, Any]:
    resp = requests.get(_url("/documents"), headers=_auth(token), timeout=TIMEOUT)
    _raise_for(resp)
    return resp.json()


def upload_document(token: str, filename: str, data: bytes, content_type: str) -> dict[str, Any]:
    resp = requests.post(
        _url("/documents"),
        headers=_auth(token),
        files={"file": (filename, data, content_type)},
        timeout=120,
    )
    _raise_for(resp)
    return resp.json()


def delete_document(token: str, document_id: str) -> None:
    resp = requests.delete(_url(f"/documents/{document_id}"), headers=_auth(token), timeout=TIMEOUT)
    _raise_for(resp)


def reindex_document(token: str, document_id: str) -> dict[str, Any]:
    resp = requests.post(
        _url(f"/documents/{document_id}/reindex"), headers=_auth(token), timeout=TIMEOUT
    )
    _raise_for(resp)
    return resp.json()


# ----------------------------------------------------------------------- Chat
def stream_chat(
    token: str, question: str, conversation_id: str | None
) -> Iterator[StreamEvent]:
    """Yield parsed NDJSON stream events from the backend."""
    payload = {"question": question, "conversation_id": conversation_id}
    with requests.post(
        _url("/chat/stream"),
        headers={**_auth(token), "Accept": "application/x-ndjson"},
        json=payload,
        stream=True,
        timeout=120,
    ) as resp:
        _raise_for(resp)
        for line in resp.iter_lines(decode_unicode=True):
            if not line:
                continue
            obj = json.loads(line)
            yield StreamEvent(type=obj.get("type", "token"), data=obj)


def list_conversations(token: str) -> list[dict[str, Any]]:
    resp = requests.get(_url("/chat/conversations"), headers=_auth(token), timeout=TIMEOUT)
    _raise_for(resp)
    return resp.json()


def get_conversation(token: str, conversation_id: str) -> dict[str, Any]:
    resp = requests.get(
        _url(f"/chat/conversations/{conversation_id}"), headers=_auth(token), timeout=TIMEOUT
    )
    _raise_for(resp)
    return resp.json()


# ---------------------------------------------------------------------- Admin
def dashboard(token: str) -> dict[str, Any]:
    resp = requests.get(_url("/admin/dashboard"), headers=_auth(token), timeout=TIMEOUT)
    _raise_for(resp)
    return resp.json()


def audit_logs(token: str, limit: int = 100) -> list[dict[str, Any]]:
    resp = requests.get(
        _url("/admin/audit"), headers=_auth(token), params={"limit": limit}, timeout=TIMEOUT
    )
    _raise_for(resp)
    return resp.json()


def list_users(token: str) -> list[dict[str, Any]]:
    resp = requests.get(_url("/auth/users"), headers=_auth(token), timeout=TIMEOUT)
    _raise_for(resp)
    return resp.json()


def create_user(
    token: str, email: str, full_name: str, password: str, role: str
) -> dict[str, Any]:
    resp = requests.post(
        _url("/auth/users"),
        headers=_auth(token),
        json={"email": email, "full_name": full_name, "password": password, "role": role},
        timeout=TIMEOUT,
    )
    _raise_for(resp)
    return resp.json()
