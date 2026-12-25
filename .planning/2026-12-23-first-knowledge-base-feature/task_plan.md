# First knowledge base feature

## Goal
Build M0 and M1 for DocWeft: a FastAPI and SQLite backend, a Next.js UI, and a working create, crawl, and inspect flow.

## Next Step
When requested, start M2 with source-linked search over SQLite FTS5.

## Current Phase
Complete

### Phase 1: Local application setup
- [x] Install and lock the frontend and backend dependencies.
- [x] Create the application entry points and SQLite schema.
- **Status:** complete

### Phase 2: Knowledge base, crawl, and viewer
- [x] Create a knowledge base and process the bundled documentation through a background crawl.
- [x] Connect the Next.js UI to crawl status and extracted Markdown.
- **Status:** complete

### Phase 3: Verification and delivery
- [x] Run the API integration tests and production frontend build.
- [x] Transfer to the DocWeft workspace, then verify the workflow over HTTP through the Next.js API proxy.
- **Status:** complete
