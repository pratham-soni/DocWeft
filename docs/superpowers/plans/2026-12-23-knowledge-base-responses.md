# Knowledge Base Responses and Crawl Polling Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal.** Show submitted questions and their responses in the current knowledge base, and reduce duplicate status traffic during recrawls.

**Architecture.** FastAPI saves completed answer results and sources in SQLite, keyed to the knowledge base. Next.js loads the latest saved responses when a knowledge base opens and displays a new response directly from the ask POST. The crawl view polls one request at a time with an interval that increases as progress stalls.

**Tech stack.** FastAPI, SQLite, Gemini, Next.js, React, pytest and the Node test runner.

## 1. Save and show answers

- [x] Add pytest cases in `backend/tests/test_answers.py` for the saved answer contract, persistence across reopening, the knowledge-base boundary, cleanup on deletion, no provider calls for history, and visibility of page-title lookup with a selected page or a single saved page, and startup over an existing SQLite database.
- [x] Add an answer history table in `backend/docweft/database.py` with knowledge-base foreign key and cascading deletes. Define `SavedAnswer` in `answers.py`. Store the result after the provider call and return its ID, question, timestamp and existing answer fields. `GET /api/knowledge-bases/{id}/answers` returns up to 50 responses ordered newest first.
- [x] Replace transient display in `frontend/app/ask-docs.tsx` with a Responses section. Keep the latest response visible with citations and expose saved question/answer pairs. Preserve provider error messages and guard against overlapping submissions. The history request must not make Gemini calls. Pass the selected route page ID for title lookups and validate it against the knowledge base.

## 2. Reduce crawl status traffic

- [x] Reproduce fixed-rate polling with a failing timer regression. Start checking after two seconds and increase to four and then eight seconds when status and saved-page count remain unchanged. Reset to two seconds on progress. Keep one request in flight and stop on terminal state or unmount.
- [x] Wire polling into `frontend/app/docweft-screen.tsx`. A terminal crawl triggers a single page reload. If refreshing the page list fails, keep the terminal status.

## 3. Review and validate

- [x] Have the review agent inspect changes and resolve significant findings.
- [x] Run the backend suite with mocked Gemini and the frontend timer checks and production build. Verify files in the DocWeft workspace. Leave both local dev servers alone.
- [x] Make one live Gemini request through the in-process API with bundled sample docs in a temporary SQLite database and the user's configured backend environment file. Check whether the answer, citations and saved history agree. Do not retry.
