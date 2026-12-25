# Findings and decisions

## Current requirements

- Use FastAPI and Next.js for a lightweight, single-user DocWeft portfolio project. The latest direction supersedes the original Django and distributed worker plan.
- Keep the useful product slice: bounded crawl, clean Markdown, searchable passages, cited Gemini answers, and manual refresh.
- Use Planning with Files, compare online orchestration skills, and rewrite the docs. This is a planning revision.

## Technical research

| Evidence | Decision |
|---|---|
| [FastAPI background tasks](https://fastapi.tiangolo.com/tutorial/background-tasks/) | Run one small crawl after the HTTP response in a single API process. Persist progress in SQLite. Restart marks unfinished crawls interrupted and the user can retry. |
| [Celery Redis documentation](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html) | Redis was a Celery broker in the earlier architecture. Revisit separate workers and durable delivery only if required. |
| [cachetools documentation](https://cachetools.readthedocs.io/en/latest/) | TTLCache is bounded and process-local. Shared access needs synchronization. Start without a cache and measure before adding one. |
| [SQLite FTS5](https://www.sqlite.org/fts5.html) | Use built-in keyword indexing for the small corpus. Evaluate retrieval quality before introducing embeddings. |
| [Gemini structured output](https://aistudio.google.com/docs/structured-output) and [pricing](https://aistudio.google.com/docs/pricing) | Use configurable answer generation with citation IDs. Verify account access, quota, and model choice during setup. Live Gemini was not tested. |
| [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309.html) | Follow robots rules and constrain the demo to configured documentation sources. |

## Orchestration options reviewed

| Option | Fit for DocWeft |
|---|---|
| [Planning with Files](https://github.com/OthmanAdi/planning-with-files) | Best fit for this project. The existing skill records decisions, milestones, checks, and the next action in Markdown. One agent can handle closely related changes with little handoff overhead. |
| [Superpowers Dispatching Parallel Agents](https://github.com/obra/superpowers/tree/main/skills/dispatching-parallel-agents) | Useful when two tasks are independent, such as backend and UI work after agreeing on the API contract. Already installed and optional. |
| [ZypherHQ Agent Orchestration](https://github.com/ZypherHQ/agent-orchestration-skill) | Adds a run ledger, usage estimates, and a control UI. Useful for larger multi-agent runs. Its estimates do not establish provider billing, and the extra tooling exceeds this project's needs. |

Decision: use the existing Planning with Files skill and one agent now. Add a scoped handoff only when it saves work. No new skill installation was needed.

## Earlier naming research

DocWeft remains provisional. A limited Firecrawl search found no relevant exact match, which does not establish availability. CiteNest and PageThread were suggested as unchecked alternatives. Searches surfaced existing uses of TraceLeaf and PageHarbor.

The user subsequently selected DocWeft as the project name.

## Knowledge-base research

One read-only research agent reviewed primary documentation. Its findings are integrated into [the implementation brief](../../docs/KNOWLEDGE_BASE.md). Ship SQLite FTS5 plus Gemini, benchmark whole-document input only on a tiny fixture, and defer embeddings until evaluation shows a retrieval gap. Use server-validated citations and leave sampling parameters unset for Gemini 3.5 Flash-Lite. SDK, model access, and quota are live checks for the AI milestone. See the brief for fixtures and versioned evaluation.
