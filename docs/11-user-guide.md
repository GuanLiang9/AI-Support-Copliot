# 11 — User Guide

A short guide for employees using the AI IT Support Copilot to get answers from company IT
documentation.

## Signing in
1. Open the app (your IT team will share the URL, e.g. `http://localhost:8501`).
2. Enter your **email** and **password** and click **Sign in**.
3. If you don't have an account, ask an administrator to create one.

## Asking a question
```mermaid
flowchart LR
    A[Type your question] --> B[Press Enter]
    B --> C[Answer streams in live]
    C --> D[Open 'Sources' to verify]
    D --> E[Ask a follow-up in the same chat]
```
1. Go to the **Chat** page.
2. Type a natural-language question in the box at the bottom, e.g.
   *"How do I connect to the VPN on a Mac?"*
3. The answer appears and **streams in word by word**.

### Tips for better answers
- Be specific: include the system, OS or app ("Outlook on Windows", "company VPN").
- Use the same terms your IT docs use where you can.
- If you get *"I don't have that information,"* the answer isn't in the uploaded docs — try
  re-phrasing or contact IT directly.

## Checking sources (citations)
Every grounded answer has a **📚 Sources** expander. Open it to see exactly which document(s)
and passages the answer came from, with a relevance score and a snippet. Use this to verify the
answer and find the original document.

## Follow-up questions
The Copilot remembers the current conversation, so you can ask follow-ups naturally:
- *"How do I reset my password?"* → answer
- *"And how long until it expires?"* → understood in context

Start a fresh topic with **➕ New conversation** in the sidebar.

## Conversation history
Your past conversations appear in the left sidebar. Click any one to reopen it and review the
questions, answers and sources. Only **you** can see your own conversations.

## Browsing documents
The **Documents** page lists the knowledge base — every document available to the Copilot and
whether it's been indexed (✅). You can't upload or delete (that's an admin task), but you can
see what's available to ask about.

## Good to know
- Answers come only from documents your IT team has uploaded — not the open internet.
- If something looks wrong or outdated, tell IT so they can update the source document.
- For account issues (can't log in, locked out), contact your administrator.
