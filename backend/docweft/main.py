from contextlib import asynccontextmanager
import logging
import os
from pathlib import Path
import sqlite3
from typing import Annotated

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from starlette.responses import JSONResponse, Response
from pydantic import BaseModel, StringConstraints

from .answers import ProviderError, Question, SavedAnswer, answer_question, list_answers, retrieve_sources, save_answer, title_answer
from .crawler import ROOT_URL, SOURCE_ID, crawl_pages
from .database import connect, initialize, save_page
from .public_crawl import CrawlError, PagesSkipped, crawl_public_pages, normalize_root

logger = logging.getLogger(__name__)
DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "docweft.sqlite3"


class KnowledgeBaseName(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class NewKnowledgeBase(KnowledgeBaseName):
    source_id: str | None = None
    source_url: str | None = None


def run_crawl(path: Path, crawl_id: int, knowledge_base_id: int, source_url: str | None) -> None:
    try:
        with connect(path) as db:
            db.execute("UPDATE crawls SET status = 'running' WHERE id = ?", (crawl_id,))
        count = 0
        pages = crawl_public_pages(source_url) if source_url else crawl_pages()
        for page in pages:
            count += 1
            with connect(path) as db:
                save_page(db, knowledge_base_id, page)
                db.execute("UPDATE crawls SET pages_saved = ? WHERE id = ?", (count, crawl_id))
        if count == 0:
            raise CrawlError("The source did not yield any pages.")
        status, error = "completed", None
    except PagesSkipped as exc:
        status, error = "completed", str(exc)
    except CrawlError as exc:
        logger.warning("Crawl %s stopped: %s", crawl_id, exc)
        status, error = "failed", str(exc)
    except Exception:
        logger.exception("Crawl %s failed", crawl_id)
        status, error = "failed", "The crawl stopped before completion. Try again."
    with connect(path) as db:
        db.execute("""
            UPDATE crawls SET status = ?, error = ?, finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """, (status, error, crawl_id))


def require_knowledge_base(db: sqlite3.Connection, knowledge_base_id: int) -> None:
    if not db.execute("SELECT 1 FROM knowledge_bases WHERE id = ?", (knowledge_base_id,)).fetchone():
        raise HTTPException(404, "Knowledge base not found.")


def create_app(db_path: Path | None = None) -> FastAPI:
    path = db_path if db_path is not None else Path(os.environ.get("DOCWEFT_DB_PATH", DEFAULT_DB))

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        initialize(path)
        yield

    app = FastAPI(title="DocWeft API", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def reject_cross_site_writes(request: Request, call_next):
        if request.method in {"POST", "PATCH", "DELETE"} and request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Cross-site requests cannot change DocWeft data."}, status_code=403)
        return await call_next(request)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/sources")
    def sources():
        return [{"id": SOURCE_ID, "name": "Atlas SDK sample docs", "root_url": ROOT_URL}]

    @app.post("/api/knowledge-bases", status_code=201)
    def create_knowledge_base(payload: NewKnowledgeBase):
        if payload.source_url is not None and payload.source_id is None:
            try:
                source_url = normalize_root(payload.source_url)
            except CrawlError as exc:
                raise HTTPException(422, str(exc)) from exc
            source_id = "public-url"
        elif payload.source_id == SOURCE_ID and payload.source_url is None:
            source_id, source_url = SOURCE_ID, None
        else:
            raise HTTPException(422, "Enter a website URL or choose the bundled sample.")
        with connect(path) as db:
            knowledge_base_id = db.execute("""
                UPDATE knowledge_base_id_sequence SET last_id = last_id + 1
                WHERE singleton = 1 RETURNING last_id
            """).fetchone()["last_id"]
            row = db.execute("""
                INSERT INTO knowledge_bases (id, name, source_id, source_url) VALUES (?, ?, ?, ?)
                RETURNING id, name, source_id, source_url, created_at
            """, (knowledge_base_id, payload.name, source_id, source_url)).fetchone()
            return {**dict(row), "page_count": 0}

    @app.get("/api/knowledge-bases")
    def list_knowledge_bases():
        with connect(path) as db:
            return [dict(row) for row in db.execute("""
                SELECT kb.*, (SELECT count(*) FROM pages WHERE knowledge_base_id = kb.id) AS page_count
                FROM knowledge_bases AS kb ORDER BY kb.id DESC
            """)]

    @app.patch("/api/knowledge-bases/{knowledge_base_id}")
    def rename_knowledge_base(knowledge_base_id: int, payload: KnowledgeBaseName):
        with connect(path) as db:
            row = db.execute("""
                UPDATE knowledge_bases SET name = ? WHERE id = ? RETURNING id, name
            """, (payload.name, knowledge_base_id)).fetchone()
            if row is None:
                raise HTTPException(404, "Knowledge base not found.")
            return dict(row)

    @app.get("/api/knowledge-bases/{knowledge_base_id}/answers", response_model=list[SavedAnswer])
    def get_answers(knowledge_base_id: int, q: Annotated[str, Query(max_length=200)] = "") -> list[SavedAnswer]:
        with connect(path) as db:
            require_knowledge_base(db, knowledge_base_id)
            return list_answers(db, knowledge_base_id, q)

    @app.post("/api/knowledge-bases/{knowledge_base_id}/ask", response_model=SavedAnswer)
    def ask(knowledge_base_id: int, payload: Question) -> SavedAnswer:
        with connect(path) as db:
            require_knowledge_base(db, knowledge_base_id)
            if payload.page_id is not None and db.execute("""
                SELECT 1 FROM pages WHERE knowledge_base_id = ? AND id = ?
            """, (knowledge_base_id, payload.page_id)).fetchone() is None:
                raise HTTPException(404, "Page not found in this knowledge base.")
            result = title_answer(db, knowledge_base_id, payload)
            sources = retrieve_sources(db, knowledge_base_id, payload.question) if result is None else []
        try:
            if result is None:
                result = answer_question(payload.question, sources)
        except ProviderError as exc:
            raise HTTPException(exc.status_code, str(exc)) from None
        with connect(path) as db:
            saved = save_answer(db, knowledge_base_id, payload.question, result)
            if saved is None:
                raise HTTPException(404, "Knowledge base not found.")
            return saved

    @app.delete("/api/knowledge-bases/{knowledge_base_id}", status_code=204)
    def delete_knowledge_base(knowledge_base_id: int):
        with connect(path) as db:
            db.execute("BEGIN IMMEDIATE")
            require_knowledge_base(db, knowledge_base_id)
            active = db.execute("""
                SELECT 1 FROM crawls
                WHERE knowledge_base_id = ? AND status IN ('queued', 'running')
            """, (knowledge_base_id,)).fetchone()
            if active:
                raise HTTPException(409, "Wait for this crawl to finish before removing the knowledge base.")
            db.execute("""
                DELETE FROM page_search WHERE rowid IN (
                    SELECT id FROM pages WHERE knowledge_base_id = ?
                )
            """, (knowledge_base_id,))
            db.execute("DELETE FROM pages WHERE knowledge_base_id = ?", (knowledge_base_id,))
            db.execute("DELETE FROM crawls WHERE knowledge_base_id = ?", (knowledge_base_id,))
            db.execute("DELETE FROM knowledge_bases WHERE id = ?", (knowledge_base_id,))
        return Response(status_code=204)

    @app.post("/api/knowledge-bases/{knowledge_base_id}/crawls", status_code=202)
    def start_crawl(knowledge_base_id: int, tasks: BackgroundTasks):
        try:
            with connect(path) as db:
                db.execute("BEGIN IMMEDIATE")
                require_knowledge_base(db, knowledge_base_id)
                source = db.execute("SELECT source_url FROM knowledge_bases WHERE id = ?",
                                    (knowledge_base_id,)).fetchone()
                row = db.execute("""
                    INSERT INTO crawls (knowledge_base_id, status) VALUES (?, 'queued') RETURNING *
                """, (knowledge_base_id,)).fetchone()
        except sqlite3.IntegrityError as exc:
            if "single_active_crawl" not in str(exc):
                raise
            raise HTTPException(409, "A crawl is already running.") from exc
        tasks.add_task(run_crawl, path, row["id"], knowledge_base_id, source["source_url"])
        return dict(row)

    @app.get("/api/knowledge-bases/{knowledge_base_id}/crawls/latest")
    def latest_crawl(knowledge_base_id: int):
        with connect(path) as db:
            require_knowledge_base(db, knowledge_base_id)
            row = db.execute("""
                SELECT * FROM crawls WHERE knowledge_base_id = ? ORDER BY id DESC LIMIT 1
            """, (knowledge_base_id,)).fetchone()
            return dict(row) if row else None

    @app.get("/api/crawls/{crawl_id}")
    def crawl_status(crawl_id: int):
        with connect(path) as db:
            row = db.execute("SELECT * FROM crawls WHERE id = ?", (crawl_id,)).fetchone()
            if row is None:
                raise HTTPException(404, "Crawl not found.")
            return dict(row)

    @app.get("/api/knowledge-bases/{knowledge_base_id}/pages")
    def list_pages(knowledge_base_id: int):
        with connect(path) as db:
            require_knowledge_base(db, knowledge_base_id)
            return [dict(row) for row in db.execute("""
                SELECT id, title, url, updated_at FROM pages
                WHERE knowledge_base_id = ? ORDER BY id
            """, (knowledge_base_id,))]

    @app.get("/api/knowledge-bases/{knowledge_base_id}/pages/{page_id}")
    def get_page(knowledge_base_id: int, page_id: int):
        with connect(path) as db:
            row = db.execute("""
                SELECT id, title, url, updated_at, markdown FROM pages
                WHERE knowledge_base_id = ? AND id = ?
            """, (knowledge_base_id, page_id)).fetchone()
            if row is None:
                raise HTTPException(404, "Page not found in this knowledge base.")
            return dict(row)

    return app


app = create_app()
