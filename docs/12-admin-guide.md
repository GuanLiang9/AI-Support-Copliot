# 12 — Admin Guide

Guidance for IT administrators managing the Copilot's knowledge base, users and monitoring.

## Administrator responsibilities
```mermaid
flowchart TD
    A[Curate the knowledge base] --> B[Upload & maintain documents]
    A --> C[Reindex when content/settings change]
    D[Manage users] --> E[Create accounts & assign roles]
    F[Monitor] --> G[Dashboard metrics]
    F --> H[Top questions → spot doc gaps]
    F --> I[Audit log → security & usage]
```

## First-time setup
1. Log in with the seed admin (`SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD`).
2. **Immediately create your own admin account** and use it day-to-day.
3. Upload an initial set of high-value documents (password resets, VPN, top FAQs).

## Managing documents
On the **Documents** page (admins see extra controls):

| Action | How | When |
|--------|-----|------|
| **Upload** | "Upload a document" → choose PDF/DOCX/TXT → *Upload & index* | Add new knowledge |
| **Reindex** | *Reindex* on a document | After editing source content, changing chunking settings, or to retry a `failed` doc |
| **Delete** | *Delete* on a document | Remove outdated/incorrect content (also deletes its chunks) |

**Status meanings:** ⏳ pending · ⚙️ processing · ✅ indexed · ❌ failed (hover/see the error).

### Document hygiene best practices
- Prefer **text-based** PDFs/DOCX; scanned image-only PDFs won't extract (no OCR).
- Keep one topic per document where practical — improves retrieval precision.
- Remove superseded versions to avoid conflicting answers.
- After a bulk content update, **reindex** the affected documents.

## Managing users
**Admin → Users** tab:
- **Create user:** email, name, password, role (`user` or `admin`).
- **Roles:** `user` (ask/browse) vs `admin` (full management). Grant `admin` sparingly.
- (API also supports enabling/disabling accounts and changing roles via
  `PATCH /auth/users/{id}/active` and `/role`.)

## Monitoring — the dashboard
**Admin → Dashboard** shows:
| Metric | Use it to… |
|--------|------------|
| Documents (and # indexed) | Confirm the knowledge base is healthy |
| Users | Track adoption |
| Conversations / Questions | Measure usage volume |
| **Top questions** | **Find documentation gaps** — frequent questions with poor answers signal a doc to add or improve |

## Audit log
**Admin → Audit log** records `login`, `document_upload`, `document_reindex`,
`document_delete`, `user_create` and `question_asked` with actor, time and IP. Use it for
security review, usage analysis and compliance.

## Operational tips
- Tune retrieval centrally via env (`RETRIEVAL_TOP_K`, `RETRIEVAL_MIN_SCORE`, `CHUNK_SIZE`,
  `CHUNK_OVERLAP`) — see [04 — Technical Design](04-technical-design.md). Reindex after changes.
- To upgrade answer quality, point `LLM_MODEL` at a stronger model, or switch
  `EMBEDDING_PROVIDER=openai` (remember to update `EMBEDDING_DIM` and reindex).
- Review the LLM provider's data-handling terms before uploading sensitive documents;
  embeddings are computed locally, but questions + retrieved context are sent to the LLM.
- Back up the Postgres volume regularly (see [09 — Deployment Guide](09-deployment-guide.md)).
