# Task Plan: Documentation crawler project planning

## Goal
Deliver and maintain an implementation-ready plan for DocWeft, a lightweight FastAPI and Next.js documentation crawler with cited AI answers. This task produces planning documents.

## Next Step
When implementation is requested, begin M0 from docs/IMPLEMENTATION_BACKLOG.md. The first visible feature is creating a knowledge base and inspecting its fixture crawl.

## Current Phase
Complete. Research and setup delivered. Build milestones remain pending.

## Phases

### Phase 1: Requirements & Discovery
- [x] Confirm the original backend choice, Next.js frontend, practical AI, and resume objective
- [x] Inspect workspace and initialize the selected named plan
- [x] Record official sources, limitations, and naming findings
- **Status:** complete

### Phase 2: Product and architecture
- [x] Define scope, name options, user journeys, architecture, schema, and API contracts
- [x] Define crawler, retrieval, citation, refresh, and failure behavior
- **Status:** complete

### Phase 3: Delivery roadmap
- [x] Create ordered milestones with dependencies and acceptance checks
- [x] Specify tests, evaluations, deployment, operations, costs, and agent handoffs
- **Status:** complete

### Phase 4: Planning verification
- [x] Check document links, API/schema consistency, and coverage of the user's request
- [x] Validate planning-file format and record results without claiming application tests ran
- **Status:** complete

### Phase 5: Delivery
- [x] Save planning files and concise project entry point
- [x] Prepare name recommendations and direct links for delivery
- **Status:** complete

### Phase 6: Lightweight stack revision
- [x] Research job execution, cache libraries, and orchestration options.
- [x] Rewrite the project documents and working rules around the lightweight stack.
- [x] Verify the revised documents and record the handoff.
- **Status:** complete

### Phase 7: Knowledge-base research and project setup
- [x] Collect delegated research on ingestion, retrieval, citations, and temperature.
- [x] Install and verify one online skill per requested role.
- [x] Save the build prerequisites and first feature acceptance checks.
- [x] Move the existing project folder to DocWeft and verify the files at the new path.
- **Status:** complete

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| One planning agent | Research and architecture are closely coupled; bounded parallel tool calls are sufficient |
| Keep implementation pending | The user requested project planning, not application construction |
| Public static documentation first | Makes crawler correctness and grounded answers feasible at portfolio scale |
| DocWeft as provisional name | Connects documentation to woven knowledge; limited search is not availability clearance |
| Separate product plan and execution backlog | Keeps the main chat concise while retaining implementable detail |
| FastAPI, Next.js, SQLite/FTS5, and Gemini | Fits the bounded local demo and keeps the cited search workflow |
| One in-process crawl with persisted status | Removes the broker and worker infrastructure while keeping progress and manual retry |
| Keep Planning with Files | Existing Markdown workflow fits the single-agent project |

## Errors Encountered
| Error | Resolution |
|-------|------------|
| Broad searches returned some irrelevant or newer-version references | Used primary documentation for decisions and recorded version checks for M0 |
