# DocWeft

**Turn documentation into answers you can trace.**

DocWeft is a FastAPI + Next.js portfolio project that crawls a bounded documentation website, builds searchable knowledge, and returns AI answers with source citations.

**Current status: the local app can create a knowledge base, crawl the bundled Atlas SDK documentation, and display extracted pages.**

- [Current API reference](docs/API.md)
- [Complete product and technical plan](docs/PROJECT_PLAN.md)
- [Implementation milestones and acceptance checks](docs/IMPLEMENTATION_BACKLOG.md)
- [Knowledge-base design and prerequisites](docs/KNOWLEDGE_BASE.md)
- [Research findings and official references](.planning/2026-12-23-documentation-crawler-project-plan/findings.md)
- [Planning task and next action](.planning/2026-12-23-documentation-crawler-project-plan/task_plan.md)
- [Progress and validation record](.planning/2026-12-23-documentation-crawler-project-plan/progress.md)
- [Agent working rules](AGENTS.md)

Planned delivery: safe extraction → bounded background crawling → SQLite full-text search → cited answers → incremental refresh → evaluated demo.

Proposed stack: FastAPI, Next.js/TypeScript, SQLite/FTS5, HTTPX/Beautiful Soup, and Gemini. One API process runs the crawl and SQLite stores its progress.

Open a knowledge base at `/knowledge-bases/<id>` or bookmark an extracted page at `/knowledge-bases/<id>/pages/<page-id>`. Use **Remove** from the library or knowledge base view to delete its saved pages and crawl history after confirmation.

## Ask your docs

Open a knowledge base with extracted pages, select **Ask your docs**, and enter a question. DocWeft searches the saved pages in that knowledge base and shows supporting excerpts with links to the extracted pages.

To enable generated answers, copy [the backend template](backend/.env.example) to `backend/.env` and enter your key:

```sh
cd backend
.venv/bin/python -m pip install -r requirements.lock
cp -n .env.example .env
nano .env
```

Set `GEMINI_API_KEY` in that file. Optionally set `DOCWEFT_GEMINI_MODEL` to use a different structured-output model. The default is `gemini-3.5-flash-lite`. DocWeft reads `backend/.env` when preparing an answer. An existing shell variable takes precedence over the file. Keep the key in `backend/.env`, which Git ignores. When Gemini is configured, DocWeft sends the question and retrieved excerpts to Gemini. Leave the key blank to display matching passages locally.

See the [Ask your docs requirements](docs/ASK_YOUR_DOCS.md) and [implementation plan](docs/superpowers/plans/2026-12-23-ask-your-docs.md).

## Run locally

Use Python 3.13 with SQLite FTS5 and Node.js 22. In one terminal:

```sh
cd backend
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
./dev
```

On subsequent runs, start the backend with `./backend/dev` from the project root or `./dev` from the backend directory. The launcher listens on localhost port 8000, reloads on Python code changes, and uses the existing backend .env setup.

In a second terminal, from the project root:

```sh
cd frontend
npm ci
npm run dev
```

Open [DocWeft](http://127.0.0.1:3000). Create a knowledge base using a public **Documentation URL** such as `https://www.iana.org/help/example-domains`, select **Start crawl**, and open a page under **Extracted pages**. Select **Try sample docs** in the form for an offline run.

Public crawls fetch static HTML over HTTPS, honor robots.txt, and follow up to 25 pages, two links deep, on the same host and in the selected path section. Use the final HTTPS URL without query parameters. Sites that require a login or browser-rendered content are outside this crawl mode. The offline sample follows links between four bundled HTML files and makes no network requests. SQLite is created at `backend/data/docweft.sqlite3` by default. Keep one API worker so restart handling can mark interrupted crawls correctly. Set `DOCWEFT_DB_PATH` to use a different local database file.

Run the API tests with `.venv/bin/python -m pytest -q` from `backend` and the frontend build with `npm run build` from `frontend`.
