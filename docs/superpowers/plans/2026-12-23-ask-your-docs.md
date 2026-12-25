# Ask Your Docs Implementation Plan

> Use the executing-plans workflow for implementation, TDD for verification, and requesting-code-review for the final review. Steps use checkboxes.

**Goal:** Ask a question inside a knowledge base and inspect the passages that support the response.

**Architecture:** A knowledge-base-scoped FastAPI route reads existing SQLite FTS5 data and returns excerpts or uses Gemini structured output. Next.js renders the question form and answers in the current knowledge base view.

**Tech Stack:** FastAPI, SQLite FTS5, HTTPX, Gemini, Next.js, TypeScript.

**Spec:** [Ask Your Docs requirements](../../ASK_YOUR_DOCS.md).

## Global constraints

- No app servers or live Gemini requests during development and verification.
- No database migration or new dependency. Preserve existing routes, URLs and crawl data.
- There is no Git metadata. Use an isolated temporary workspace and a written ledger rather than inventing commits.
- Four roles: root plans and integrates, developer executes, tester writes and runs tests, reviewer reviews. Separate tester and reviewer evidence survives the handoff.

## Shared contract

`POST /api/knowledge-bases/{knowledge_base_id}/ask`, JSON `{"question":"How many retries?"}` with trimmed length 1–1000.

Success JSON: `{status: "answered" | "excerpts" | "insufficient_evidence", answer: string | null, sources: {id: number, title: string, url: string, excerpt: string}[]}`. Each source ID is the saved page ID. For an answer, return only cited sources; for excerpts return the retrieved sources; for insufficient evidence return no sources and a null answer. HTTP 404 for a missing knowledge base, 422 for malformed input, 502 for invalid upstream output or transport failure, and 503 for upstream quota/temporary unavailability when applicable. Never include credentials or upstream bodies in errors.

## Review focus

1. Foreign-base evidence stays out of both results and provider requests, even if it would rank higher.
2. SQL FTS syntax in a question is treated as text. Empty and unsupported results skip the provider.
3. Unknown or malformed model citations cannot produce a trusted answer.
4. A slow response from one knowledge base cannot overwrite a different knowledge base's panel.
5. Timeouts, missing credentials, and failed responses show distinct accurate states.

## Task 1: Backend retrieval and answers

**Files:** Create `backend/docweft/answers.py`; edit `backend/docweft/main.py`.

- [x] Tester writes `backend/tests/test_answers.py` first. Run the focused tests and record failure due to the missing route.
- [x] Implement the shared POST contract. Use FTS5 `MATCH` with bounded, sanitized literal terms, filter `p.knowledge_base_id` before sorting/limit, and select short windows near the matches.
- [x] Use the existing HTTPX dependency and Google's `generateContent` structured output. Use an env-only key, fixed Google origin, no external tools, and bounded question, evidence, output and timeout. Validate status, nonempty answer, and cited IDs server-side.
- [x] Run focused tests and the full API suite in a temporary database. Expected: offline excerpts, scoped/empty results, grounded answer, invalid response and provider errors pass.

## Task 2: Answer panel and citations

**Files:** Create `frontend/app/ask-docs.tsx`; edit `frontend/app/docweft-screen.tsx` and `frontend/app/globals.css`.

- [x] Add the demo-inspired Ask your docs panel to a knowledge base, with disabled/busy state and useful empty, excerpts and error text.
- [x] Render plain answer text and anchored citations linking to the existing saved page route. Keep responses scoped to the active view. Respect page route navigation.
- [x] Run the production build. Expected: TypeScript and both existing dynamic routes pass.

## Task 3: Review and handoff

- [x] Independently review all implementation and test files against the review focus. Record and address actionable findings, then rerun relevant checks.
- [x] Document endpoint, how to ask with or without Gemini, and why provider output was not verified live.
- [x] Transfer verified changes to DocWeft and confirm the existing project data and servers were not touched.

## Verification record

- 12 RED cases confirmed before initial implementation.
- Independent reviewer found a clipping regression, which failed before the fix.
- Final backend suite: 35 passed. Next.js production build passed.
- No servers or live Gemini requests were made.
