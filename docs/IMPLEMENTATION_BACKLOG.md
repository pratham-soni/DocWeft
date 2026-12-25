# DocWeft implementation backlog

All build milestones are pending. The [project plan](PROJECT_PLAN.md) defines the scope and the [knowledge-base brief](KNOWLEDGE_BASE.md) specifies the creation, retrieval and evaluation flow. Build each milestone in order using the controlled documentation fixture. Keep the UI prototype as a design reference.

| Milestone | Build | Completion check |
|---|---|---|
| M0 · Local setup | Create the FastAPI and Next.js skeletons, lock compatible dependencies, and initialize a SQLite file with FTS5. Add a backend-only Gemini configuration and a fake provider. | A fresh checkout can start the UI and one API worker. The UI reaches the API, and an FTS query finds seeded text. Live Gemini access is checked separately with configured credentials. |
| M1 · Create, crawl and inspect | Create a named knowledge base from an approved source. Add bounded fetching, robots checks, Markdown extraction, SQLite page storage, one in-process crawl, progress polling, and the document viewer. | Create returns an empty knowledge base. Its fixture crawl stays within configured bounds and populates only that knowledge base. The viewer preserves headings and code. Duplicate start returns 409, and a restart marks an active run interrupted. A manual retry works. |
| M2 · Search and ask | Index sections with FTS5, build the search and answer screens, and connect Gemini. Bound the evidence and validate citation IDs server-side. | A known question returns a cited passage. A missing answer can abstain. Invalid citation IDs and provider timeouts fail visibly, with passages available separately. |
| M3 · Refresh and demo | Add content comparison, changed-page indexing, freshness labels, and a concise run summary. Document setup, record a demo, and evaluate 20 questions with fixed expectations. | Changing a fixture fact updates search and new answers. Unchanged pages skip reindexing. Temporary source errors preserve last good content with a stale label. Record results with sample size and limitations. |

Use pytest with controlled HTTP and AI fixtures. Verify the happy path in one browser walkthrough from source selection to a refreshed answer. Keep search uncached initially. Benchmark repeated retrieval before adding cachetools, and inspect missed paraphrases before adding embeddings.

Use Planning with Files to retain milestone state and checks. Work with one agent by default. When an independent frontend or backend task benefits from delegation, use the installed Dispatching Parallel Agents skill after agreeing on the API contract. Assign separate files and give the worker a short brief with one completion check. Return findings and test results to the coordinator. A separate orchestration runtime is unnecessary for this plan.

Start with **M0** when implementation is requested.
