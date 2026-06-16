# 03 — Functional Design

This document describes *what* the system does from a user's perspective: roles, use cases,
and functional requirements.

## Actors & roles
| Role | Description | Capabilities |
|------|-------------|--------------|
| **User** | Any authenticated employee | Ask questions, stream answers with citations, view own conversation history, browse the document catalog |
| **Admin** | IT administrator | All user capabilities **plus** upload/delete/reindex documents, manage users, view dashboard and audit log |

## Use-case overview
```mermaid
flowchart TD
    subgraph User
        UC1[Log in]
        UC2[Ask a question]
        UC3[View citations]
        UC4[Continue conversation / follow-up]
        UC5[Browse documents]
    end
    subgraph Admin
        UC6[Upload document]
        UC7[Reindex / delete document]
        UC8[Manage users]
        UC9[View dashboard]
        UC10[View audit log]
    end
    UC1 --> UC2 --> UC3
    UC2 --> UC4
    UC6 --> UC7
    UC1 --> UC9
```

## Functional requirements

### FR-1 Authentication & authorization
- Users authenticate with email + password and receive a JWT.
- Endpoints enforce role-based access; admin-only operations reject `user` tokens with 403.
- Inactive accounts cannot authenticate.

### FR-2 Document management
- Admins upload **PDF, DOCX or TXT** files (size-limited, type-validated).
- Each document tracks a lifecycle status: `pending → processing → indexed` (or `failed`).
- Admins can **reindex** (re-run the pipeline) or **delete** (removes chunks + file).
- All authenticated users can **view** the document catalog and per-document status.

### FR-3 RAG question answering
- Users ask natural-language questions.
- The system retrieves the most relevant chunks and generates an answer grounded in them.
- Answers include **citations** (document filename, chunk index, similarity score, snippet).
- If no relevant content is found, the system responds that it doesn't have the information
  rather than fabricating an answer.

### FR-4 Conversations
- Questions are grouped into **conversations**; follow-up questions reuse prior turns as context.
- Users can list their conversations and reopen any to view full history.
- A new conversation is created automatically when none is specified.

### FR-5 Streaming
- Answers stream token-by-token to the UI for a responsive experience (NDJSON protocol).

### FR-6 Admin dashboard
- Shows counts of documents (and how many indexed), users, conversations and questions.
- Shows the **most frequently asked questions**.

### FR-7 Audit logging
- The system records uploads, reindexes, deletes, logins, user-management actions and every
  question asked, with actor, timestamp, IP and contextual details.

## Non-functional requirements
| Category | Requirement |
|----------|-------------|
| **Security** | Hashed passwords, JWT auth, RBAC, input validation, audit trail |
| **Reliability** | Indexing failures are captured per-document, never crash the service |
| **Performance** | HNSW vector index for sub-second retrieval; batched embeddings |
| **Portability** | Runs anywhere Docker runs; AI providers swappable via env |
| **Observability** | Structured (JSON) logs; audit log; health endpoint |
| **Maintainability** | Typed, layered, tested code following SOLID |

## Out of scope (current version)
Multi-tenant document permissions, SSO/OIDC, refresh tokens, and hybrid (keyword+vector)
search are planned enhancements — see the [Roadmap](../README.md#-roadmap).
