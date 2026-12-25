# DocWeft project plan

DocWeft turns a small documentation site into a searchable knowledge base with cited AI answers. The MVP is a single-user portfolio demo with a Next.js frontend, one FastAPI process, and one SQLite file. The [existing UI prototype](../sites/docweft-demo/dist/index.html) is a visual reference with sample data. The application build remains pending.

## Demo scope

- Choose a preconfigured public documentation source, starting with an owned sample site. Each knowledge base covers one hostname and documentation path. Start with a 25-page cap per run and a depth limit of two.
- Start a crawl, watch its progress, and inspect extracted Markdown with source links.
- Search the indexed text or ask Gemini a question. Open the supporting excerpt for each citation.
- Run a manual refresh. Show which pages changed and verify that a changed fact appears in new answers.

Use a local, single-user environment for development and live crawling. A shareable portfolio demo can use the seeded UI with simulated interactions. Accounts, arbitrary URL fetching, browser rendering, scheduled crawls, multi-worker deployment, and agent frameworks are outside the MVP.

## Stack choices

| Component | Choice | Why |
|---|---|---|
| UI | Next.js and TypeScript | Preserves the chosen frontend stack and gives the dashboard, crawl progress, document viewer, and answer panel one typed API client. |
| API | FastAPI, Pydantic, and Uvicorn | A small typed JSON API with request validation and generated OpenAPI. Run one API worker. |
| Crawler | HTTPX, Beautiful Soup, deterministic Markdown conversion | Fetch and extract static documentation while preserving headings, code, and links. This stage needs no AI calls. |
| Data and search | Python's SQLite library and SQLite FTS5 | Store crawl status, content, and a keyword index in one file. Verify FTS5 availability during setup. |
| AI | Gemini through the Google Gen AI Python SDK | Generate an answer from the retrieved passages. A fake provider supports tests and demos without an API key. |
| Cache | Start with none. Consider cachetools.TTLCache if measurement justifies it | A bounded in-process cache can reuse search results briefly without a service. SQLite remains the source of truth. |
| Verification | pytest and one browser smoke flow | Tests cover crawler behavior, progress, refresh, and grounded answers with fixtures. |

### Why Celery and Redis were in the earlier plan

Celery would execute crawl jobs in workers separate from the API. Redis would act as the **broker** that passes those jobs to workers. Redis can also serve as a cache, but cross-process caching was not the reason it was proposed. Separate workers and a broker make sense if jobs must survive API restarts and resume automatically, or if scaling workers separately becomes important. That would also require suitable queue persistence, retry settings, and idempotent job handling. [Celery’s Redis broker documentation](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html)

For this MVP, FastAPI accepts one crawl at a time, returns HTTP 202, and runs it after responding with BackgroundTasks. SQLite stores progress and completed pages. If the process stops mid-crawl, mark the run interrupted at startup and let the user retry. [FastAPI background task guidance](https://fastapi.tiangolo.com/tutorial/background-tasks/)

A cache library can replace **Redis-as-cache** for one process. It does not execute work, pass job messages, or persist progress. Consider TTLCache for repeated search results only if profiling finds a benefit. Key it by knowledge base, index revision, and query parameters. Keep it bounded, synchronize shared access, and treat an empty cache after restart as normal. [cachetools documentation](https://cachetools.readthedocs.io/en/latest/)

## Architecture and API

```mermaid
flowchart LR
    U[Next.js UI] --> A[Single FastAPI process]
    A --> C[Background crawl]
    C --> S[(SQLite and FTS5)]
    A --> S
    A --> G[Gemini for cited answers]
```

| Route | Behavior |
|---|---|
| GET /api/sources | List approved documentation sources for the creation form. |
| GET /api/knowledge-bases | List created knowledge bases and their index status. |
| POST /api/knowledge-bases | Create an empty knowledge base with a display name and an approved source ID. |
| POST /api/knowledge-bases/{id}/crawls | Create a run and return 202 with a run ID. The same route starts a manual refresh. Return 409 if a run is active. |
| GET /api/crawls/{id} | Provide status, page counters, errors, and change counts for polling. |
| GET /api/knowledge-bases/{id}/pages | List indexed pages and their last check dates. |
| GET /api/pages/{id} | Show extracted Markdown, its source URL, and freshness. |
| GET /api/knowledge-bases/{id}/search | Return ranked passages and their source references. |
| POST /api/knowledge-bases/{id}/ask | Return a cited answer, insufficient evidence, or an explicit provider error. |

Use tables for sources, crawl runs, pages, and searchable sections. Use a short transaction to reserve the single global crawl slot before scheduling the task, with persisted states of queued, running, completed, completed with errors, failed, or interrupted. A unique constraint prevents multiple active runs. Open database connections where they are used, and avoid holding transactions open during network calls. Restart reconciliation assumes one worker and one local database file.

## Crawl, retrieve, and answer

1. Visit approved static HTML sources within the configured boundaries. Respect robots rules, validate every destination and redirect, and reject internal network destinations. Apply time, body-size, pace, and request caps. The local fixture uses an injected test transport. [Robots Exclusion Protocol](https://www.rfc-editor.org/rfc/rfc9309.html)
2. Clean the HTML, split it by heading, and retain each passage’s URL and heading. Store page content, its fingerprint, and FTS entries together. On recrawl, skip reindexing unchanged content. A changed page replaces its old search entries in the same transaction and increments the knowledge base revision. Keep the last good copy on transient failures and label it stale. A page outside a capped run retains its previous status.
3. Rank passages with SQLite FTS5. Pass at most five relevant passages within a fixed input budget to Gemini. Gemini drafts the answer and returns passage IDs. The API validates IDs against that request’s evidence, builds citations from stored URLs, and returns insufficient evidence when warranted. Treat fetched text as untrusted evidence. No tool calls are part of the answer flow. [SQLite FTS5](https://www.sqlite.org/fts5.html) · [Gemini structured output](https://aistudio.google.com/docs/structured-output)
4. Keep Gemini model selection configurable and the key in the backend. Verify availability and quota on the actual account during implementation. Use one generation request per question and skip it for search-only requests. For Gemini failures, retain the option to show matching passages. [Gemini pricing and tiers](https://aistudio.google.com/docs/pricing)

RAG works with keyword retrieval. Add embeddings only if the evaluation shows that natural-language paraphrases frequently miss relevant passages. Start with this small corpus before considering a vector database.

## Completion and resume evidence

Record a walkthrough with a controlled fixture that changes a retry limit from 3 to 5. Show a crawl, a cited answer, the refresh, and the updated answer. Test interrupted runs and out-of-scope links. Evaluate at least 20 questions covering exact terms, paraphrases, and unsupported questions. Record supporting-passage recall, citation support, and abstentions. Publish measured values with the sample size and conditions.

Resume wording after implementation: “Built DocWeft, a FastAPI and Next.js documentation crawler with SQLite full-text search, background crawl progress, incremental indexing, and cited Gemini answers.”

See the [implementation backlog](IMPLEMENTATION_BACKLOG.md), [knowledge-base implementation brief](KNOWLEDGE_BASE.md), and [research notes](../.planning/2026-12-23-documentation-crawler-project-plan/findings.md).
