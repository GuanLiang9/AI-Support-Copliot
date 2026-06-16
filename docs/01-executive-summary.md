# 01 — Executive Summary

## The problem
IT support teams spend a disproportionate amount of time answering the **same questions**:
"How do I reset my VPN password?", "Where is the printer driver?", "What's the policy on
personal devices?". The answers usually already exist — buried in SOPs, runbooks, policy PDFs
and knowledge articles that employees can't find or won't read.

## The solution
The **AI IT Support Copilot** turns that documentation into an instant, conversational support
agent. Administrators upload the company's IT documents; the system extracts, chunks and indexes
them into a vector database. Employees then ask questions in plain language and receive concise,
**source-cited** answers generated *only* from the approved documentation.

```mermaid
flowchart LR
    A[IT uploads SOPs, runbooks, policies] --> B[(Indexed knowledge base)]
    C[Employee asks a question] --> D{RAG Copilot}
    B --> D
    D --> E[Cited, grounded answer in seconds]
    E --> F[Fewer repetitive tickets for IT]
```

## Business value
| Outcome | How it's achieved |
|---------|-------------------|
| **Deflect repetitive tickets** | Self-service answers available 24/7 |
| **Consistent, accurate answers** | Responses grounded in approved docs, with citations |
| **Faster onboarding** | New staff query institutional knowledge instantly |
| **Governance & trust** | Audit log of every question and action; "I don't know" guardrail prevents fabrication |
| **Low running cost** | Free OpenRouter chat models + local embeddings (no per-token embedding cost) |

## Who uses it
- **Employees (role: `user`)** — ask questions, browse the document catalog, revisit history.
- **IT administrators (role: `admin`)** — manage documents and users, monitor the dashboard
  and audit log.

## Key differentiators (engineering)
- **Grounded RAG** with explicit citations and a no-hallucination guardrail.
- **Vendor-agnostic AI layer** — swap LLM/embedding providers via configuration only.
- **Clean Architecture** with clear API/service/repository/provider boundaries.
- **Production posture** — Docker Compose deployment, structured logging, audit trail,
  automated tests, typed code.

## Status & scope
This repository is a complete, runnable reference implementation intended for portfolio /
evaluation use. The [Roadmap](../README.md#-roadmap) lists planned hardening (SSO, hybrid
search, migrations, observability) for a full production rollout.
