import json

import httpx
import pytest
from fastapi.testclient import TestClient

from docweft.crawler import Page
from docweft.database import connect, save_page
from docweft.main import create_app


QUESTION = "What is the nebula retry limit?"
EXPECTED_URL = "https://sample.docweft.example/docs/nebula.html"
EXPECTED_PASSAGE = "The nebula retry limit is 3."
FOREIGN_PASSAGE = "The nebula retry limit is 900."
FAKE_KEY = "local-test-key-not-a-credential"


@pytest.fixture(autouse=True)
def isolated_backend_env(tmp_path, monkeypatch):
    from docweft import answers

    monkeypatch.setattr(answers, "BACKEND_ENV_FILE", tmp_path / "unused.env")

@pytest.fixture
def docs(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("DOCWEFT_GEMINI_MODEL", raising=False)
    path = tmp_path / "answers.sqlite3"
    with TestClient(create_app(path)) as client:
        bases = [
            client.post("/api/knowledge-bases", json={
                "name": name, "source_id": "sample-docs",
            }).json()["id"]
            for name in ["Selected docs", "Other docs", "Empty docs"]
        ]
        with connect(path) as db:
            save_page(db, bases[0], Page(EXPECTED_URL, "Nebula", EXPECTED_PASSAGE))
            save_page(db, bases[0], Page(f"{EXPECTED_URL}/other", "Nebula overview", "Nebula jobs run on a schedule."))
            for number in range(7):
                save_page(db, bases[1], Page(
                    f"https://foreign.example/{number}", "Nebula retry limit",
                    f"{FOREIGN_PASSAGE} " * 5,
                ))
        yield client, bases


def ask(client, base_id, question=QUESTION):
    return client.post(f"/api/knowledge-bases/{base_id}/ask", json={"question": question})


def answer_fields(payload):
    return {field: payload[field] for field in ("status", "answer", "sources")}


def history(client, base_id):
    return client.get(f"/api/knowledge-bases/{base_id}/answers")


def answer_payload(answer):
    return {"candidates": [{"content": {"role": "model", "parts": [
        {"text": json.dumps(answer)},
    ]}, "finishReason": "STOP", "index": 0}]}


def gemini_stub(monkeypatch, result):
    calls = []
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)

    def fake_post(url, **options):
        calls.append((str(url), options))
        if isinstance(result, Exception):
            raise result
        return httpx.Response(200, json=answer_payload(result), request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    return calls


def test_missing_knowledge_base_returns_404(docs):
    client, _ = docs
    response = ask(client, 9999)
    assert response.status_code == 404
    assert response.json().get("detail") != "Not Found"


@pytest.mark.parametrize("question", ["     ", "q" * 1001])
def test_invalid_question_returns_422(docs, question):
    client, (selected, *_others) = docs
    assert ask(client, selected, question).status_code == 422


def test_lexical_excerpts_are_scoped_before_result_limit(docs):
    client, (selected, *_others) = docs
    # A syntax-like question still finds the local document instead of escaping FTS.
    response = ask(client, selected, 'nebula "retry" OR (limit*)')
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "excerpts"
    assert result["answer"] is None
    assert 1 <= len(result["sources"]) <= 5
    assert sum(len(source["excerpt"]) for source in result["sources"]) <= 6000
    primary = next(source for source in result["sources"] if source["url"] == EXPECTED_URL)
    assert primary["title"] == "Nebula"
    assert primary["excerpt"] == EXPECTED_PASSAGE
    assert all("foreign.example" not in source["url"] for source in result["sources"])


def test_unmatched_question_and_empty_base_skip_provider(docs, monkeypatch):
    client, (selected, _other, empty) = docs
    calls = gemini_stub(monkeypatch, {"status": "answered", "answer": "unused", "source_ids": [1]})
    for base, question in [(selected, "xzzunfindable"), (empty, QUESTION)]:
        response = ask(client, base, question)
        assert response.status_code == 200
        assert answer_fields(response.json()) == {"status": "insufficient_evidence", "answer": None, "sources": []}
    assert not calls


def test_gemini_answer_only_returns_grounded_sources(docs, monkeypatch):
    client, (selected, *_others) = docs
    calls = gemini_stub(monkeypatch, {
        "status": "answered", "answer": "The limit is 3.", "source_ids": [1],
    })
    response = ask(client, selected)
    assert response.status_code == 200
    assert answer_fields(response.json()) == {
        "status": "answered", "answer": "The limit is 3.",
        "sources": [{"id": 1, "title": "Nebula", "url": EXPECTED_URL, "excerpt": EXPECTED_PASSAGE}],
    }
    assert len(calls) == 1
    url, options = calls[0]
    assert url.startswith("https://generativelanguage.googleapis.com/")
    assert "gemini-3.5-flash-lite" in url and FAKE_KEY not in url
    prompt = json.dumps(options["json"])
    assert EXPECTED_PASSAGE in prompt
    assert FOREIGN_PASSAGE not in prompt
    assert FAKE_KEY not in response.text


@pytest.mark.parametrize("invalid_id", [3, 9999])
def test_foreign_or_unknown_model_citations_are_rejected(docs, monkeypatch, invalid_id):
    client, (selected, *_others) = docs
    gemini_stub(monkeypatch, {
        "status": "answered", "answer": "A fabricated claim.", "source_ids": [invalid_id],
    })
    response = ask(client, selected)
    assert response.status_code == 502
    assert "A fabricated claim." not in response.text


def test_gemini_can_report_insufficient_evidence(docs, monkeypatch):
    client, (selected, *_others) = docs
    gemini_stub(monkeypatch, {
        "status": "insufficient_evidence", "answer": None, "source_ids": [],
    })
    response = ask(client, selected)
    assert response.status_code == 200
    assert answer_fields(response.json()) == {"status": "insufficient_evidence", "answer": None, "sources": []}


def test_provider_transport_error_does_not_leak_credentials(docs, monkeypatch):
    client, (selected, *_others) = docs
    gemini_stub(monkeypatch, httpx.ConnectError(f"transport metadata {FAKE_KEY}"))
    response = ask(client, selected)
    assert response.status_code == 502
    assert FAKE_KEY not in response.text


def test_lexical_excerpt_reaches_match_late_in_page(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    path = tmp_path / "late-match.sqlite3"
    with TestClient(create_app(path)) as client:
        base = client.post("/api/knowledge-bases", json={
            "name": "Local docs", "source_id": "sample-docs",
        }).json()["id"]
        with connect(path) as db:
            save_page(db, base, Page(
                EXPECTED_URL, "Long guide", "Ordinary setup. " * 500 + EXPECTED_PASSAGE,
            ))
        response = ask(client, base)
        assert response.status_code == 200
        sources = response.json()["sources"]
        assert EXPECTED_PASSAGE in sources[0]["excerpt"]
        assert sum(len(source["excerpt"]) for source in sources) <= 6000


def test_excerpt_includes_definitions_after_matching_comparison_heading(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    path = tmp_path / "comparison.sqlite3"
    definitions = [
        "A chatbot responds from a script.",
        "A copilot suggests the next action to a person.",
        "A workflow executes fixed steps.",
        "An agent chooses tools and adjusts its plan.",
    ]
    with TestClient(create_app(path)) as client:
        base = client.post("/api/knowledge-bases", json={
            "name": "Agent guide", "source_id": "sample-docs",
        }).json()["id"]
        with connect(path) as db:
            save_page(db, base, Page(
                EXPECTED_URL,
                "Automation guide",
                "# Overview\n\n" + "Plain setup instructions. " * 500
                + "\n\n## AI agents vs. chatbots vs. copilots vs. workflows\n\n"
                + "Words that introduce the comparison. " * 15
                + "\n\n" + "\n".join(definitions),
            ))
        result = client.post(f"/api/knowledge-bases/{base}/ask", json={
            "question": "What are the differences between AI agents, chatbots, copilots, and workflows?",
            "page_id": 1,
        })
        assert result.status_code == 200
        source, = result.json()["sources"]
        assert source["id"] == 1
        assert len(source["excerpt"]) <= 1200
        for definition in definitions:
            assert definition in source["excerpt"]


def test_provider_quota_error_returns_503_without_upstream_body(docs, monkeypatch):
    client, (selected, *_others) = docs
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)

    def rate_limited(url, **_options):
        return httpx.Response(
            429,
            json={"error": {"code": 429, "message": f"private upstream metadata {FAKE_KEY}"}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", rate_limited)
    response = ask(client, selected)
    assert response.status_code == 503
    assert FAKE_KEY not in response.text


@pytest.mark.parametrize("text", [
    "not JSON",
    '{"status":"answered","answer":"An answer.","source_ids":["1"]}',
    '{"status":"answered","answer":"An answer.","source_ids":[true]}',
    '{"status":"answered","answer":"An answer.","source_ids":[]}',
    '{"status":"insufficient_evidence","answer":"An answer.","source_ids":[]}',
])
def test_malformed_gemini_output_cannot_become_an_answer(docs, monkeypatch, text):
    client, (selected, *_others) = docs
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)

    def malformed(url, **_options):
        return httpx.Response(200, json={"candidates": [
            {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": "STOP"},
        ]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", malformed)
    response = ask(client, selected)
    assert response.status_code == 502
    assert "An answer." not in response.text


def test_excerpt_character_limit_preserves_match_after_a_long_token(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    path = tmp_path / "long-token.sqlite3"
    with TestClient(create_app(path)) as client:
        base = client.post("/api/knowledge-bases", json={
            "name": "Local docs", "source_id": "sample-docs",
        }).json()["id"]
        with connect(path) as db:
            save_page(db, base, Page(
                EXPECTED_URL, "Long guide", "Z" * 1250 + " " + EXPECTED_PASSAGE,
            ))
        response = ask(client, base)
        assert response.status_code == 200
        [source] = response.json()["sources"]
        assert EXPECTED_PASSAGE in source["excerpt"]
        assert len(source["excerpt"]) <= 1200


@pytest.mark.parametrize("override", [False, True])
def test_gemini_settings_load_from_backend_env(docs, monkeypatch, tmp_path, override):
    from docweft import answers

    client, (selected, *_others) = docs
    settings = tmp_path / ".env"
    settings.write_text('GEMINI_API_KEY="local-file-test-key"\nDOCWEFT_GEMINI_MODEL=gemini-test-file\n')
    monkeypatch.setattr(answers, "BACKEND_ENV_FILE", settings)
    if override:
        monkeypatch.setenv("GEMINI_API_KEY", "local-shell-test-key")
        monkeypatch.setenv("DOCWEFT_GEMINI_MODEL", "gemini-test-shell")

    calls = []

    def fake_post(url, **options):
        calls.append((url, options["headers"]["x-goog-api-key"]))
        return httpx.Response(200, json=answer_payload({
            "status": "answered", "answer": "The limit is 3.", "source_ids": [1],
        }), request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)
    response = ask(client, selected)
    assert response.status_code == 200
    assert response.json()["status"] == "answered"
    source = "shell" if override else "file"
    assert calls == [(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-test-{source}:generateContent",
        f"local-{source}-test-key",
    )]


def test_saved_answers_are_scoped_newest_first_and_survive_reopen(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    path = tmp_path / "saved.sqlite3"
    with TestClient(create_app(path)) as client:
        first_base = client.post("/api/knowledge-bases", json={
            "name": "Local docs", "source_id": "sample-docs",
        }).json()["id"]
        other_base = client.post("/api/knowledge-bases", json={
            "name": "Other docs", "source_id": "sample-docs",
        }).json()["id"]
        with connect(path) as db:
            save_page(db, first_base, Page(EXPECTED_URL, "Nebula", EXPECTED_PASSAGE))
            save_page(db, other_base, Page("https://foreign.example/", "Nebula elsewhere", FOREIGN_PASSAGE))
        first = ask(client, first_base, f"  {QUESTION}  ")
        assert first.status_code == 200
        first = first.json()
        assert isinstance(first["id"], int) and first["id"] > 0
        assert first["question"] == QUESTION
        assert isinstance(first["created_at"], str) and first["created_at"]
        assert first["status"] == "excerpts"
        assert first["sources"][0]["excerpt"] == EXPECTED_PASSAGE

        other = ask(client, other_base)
        assert other.status_code == 200
        other = other.json()
        assert other["sources"][0]["excerpt"] == FOREIGN_PASSAGE

        newest = ask(client, first_base, "xxunmatched")
        assert newest.status_code == 200
        newest = newest.json()
        assert newest["id"] > first["id"]
        assert newest["status"] == "insufficient_evidence"

    def unexpected_post(*args, **kwargs):
        pytest.fail("reading saved answers must never contact Gemini")

    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    monkeypatch.setattr(httpx, "post", unexpected_post)
    with TestClient(create_app(path)) as client:
        first_history = history(client, first_base)
        assert first_history.status_code == 200
        assert first_history.json() == [newest, first]
        assert history(client, other_base).json() == [other]

        assert client.delete(f"/api/knowledge-bases/{first_base}").status_code == 204
        assert history(client, first_base).status_code == 404
        assert history(client, other_base).json() == [other]
        with connect(path) as db:
            assert db.execute(
                "SELECT count(*) FROM saved_answers WHERE knowledge_base_id = ?", (first_base,),
            ).fetchone()[0] == 0


def test_only_successful_answers_are_saved_and_history_does_not_resend(docs, monkeypatch):
    client, (selected, _other, empty) = docs
    calls = gemini_stub(monkeypatch, httpx.ConnectError("offline"))
    failure = ask(client, selected)
    assert failure.status_code == 502
    assert len(calls) == 1
    response = history(client, selected)
    assert response.status_code == 200
    assert response.json() == []
    assert len(calls) == 1

    calls = gemini_stub(monkeypatch, {
        "status": "answered", "answer": "The limit is 3.", "source_ids": [1],
    })
    response = ask(client, selected)
    assert response.status_code == 200
    saved = response.json()
    assert saved["answer"] == "The limit is 3."
    assert history(client, selected).json() == [saved]
    assert history(client, empty).json() == []
    assert len(calls) == 1


def test_explicit_title_question_uses_the_only_saved_page_and_skips_gemini(tmp_path, monkeypatch):
    path = tmp_path / "title.sqlite3"
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with TestClient(create_app(path)) as client:
        base = client.post("/api/knowledge-bases", json={
            "name": "Local docs", "source_id": "sample-docs",
        }).json()["id"]
        with connect(path) as db:
            save_page(db, base, Page(EXPECTED_URL, "Nebula Operator Manual", EXPECTED_PASSAGE))

        def unexpected_post(*args, **kwargs):
            pytest.fail("a single page's saved title does not need Gemini")

        monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
        monkeypatch.setattr(httpx, "post", unexpected_post)
        response = ask(client, base, "What is the page title?")
        assert response.status_code == 200
        saved = response.json()
        assert saved["status"] == "answered"
        assert "Nebula Operator Manual" in saved["answer"]
        assert [(source["title"], source["url"]) for source in saved["sources"]] == [
            ("Nebula Operator Manual", EXPECTED_URL),
        ]
        assert history(client, base).json() == [saved]


def test_page_title_question_does_not_choose_from_zero_or_multiple_pages(docs, monkeypatch):
    client, (multiple, _other, empty) = docs
    calls = gemini_stub(monkeypatch, {
        "status": "answered", "answer": "unused", "source_ids": [1],
    })
    for base in (empty, multiple):
        response = ask(client, base, "What is the page title?")
        assert response.status_code == 200
        assert answer_fields(response.json()) == {
            "status": "insufficient_evidence", "answer": None, "sources": [],
        }
    assert not calls


def test_explicit_title_can_resolve_selected_page_without_crossing_base(docs, monkeypatch):
    client, (selected, foreign, _empty) = docs
    calls = gemini_stub(monkeypatch, {
        "status": "answered", "answer": "unused", "source_ids": [1],
    })
    selected_pages = client.get(f"/api/knowledge-bases/{selected}/pages").json()
    chosen = next(page for page in selected_pages if page["title"] == "Nebula overview")
    foreign_page = client.get(f"/api/knowledge-bases/{foreign}/pages").json()[0]
    endpoint = f"/api/knowledge-bases/{selected}/ask"

    for inaccessible_id in (foreign_page["id"], 9999):
        invalid = client.post(endpoint, json={
            "question": "What is the page title?", "page_id": inaccessible_id,
        })
        assert invalid.status_code == 404

    response = client.post(endpoint, json={
        "question": "What is the page title?", "page_id": chosen["id"],
    })
    assert response.status_code == 200
    saved = response.json()
    assert saved["status"] == "answered"
    assert "Nebula overview" in saved["answer"]
    assert [source["id"] for source in saved["sources"]] == [chosen["id"]]
    assert not calls


@pytest.mark.parametrize("page_id", [0, -1, True, "1", 2**63])
def test_invalid_page_id_returns_422_without_model(docs, monkeypatch, page_id):
    client, (selected, *_others) = docs
    calls = gemini_stub(monkeypatch, {
        "status": "answered", "answer": "unused", "source_ids": [1],
    })
    response = client.post(f"/api/knowledge-bases/{selected}/ask", json={
        "question": QUESTION, "page_id": page_id,
    })
    assert response.status_code == 422
    assert not calls


def test_answer_is_not_saved_if_base_is_deleted_during_provider_call(docs, monkeypatch, tmp_path):
    client, (selected, *_others) = docs
    monkeypatch.setenv("GEMINI_API_KEY", FAKE_KEY)
    deleted = []

    def delete_during_request(url, **_options):
        # Interleave a real DELETE after loading evidence but before Gemini
        # replies. The ask handler must never persist orphaned history.
        removed = client.delete(f"/api/knowledge-bases/{selected}")
        deleted.append(removed.status_code)
        return httpx.Response(200, json=answer_payload({
            "status": "answered", "answer": "The limit is 3.", "source_ids": [1],
        }), request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", delete_during_request)
    response = ask(client, selected)
    assert deleted == [204]
    assert response.status_code == 404
    with connect(tmp_path / "answers.sqlite3") as db:
        assert db.execute(
            "SELECT count(*) FROM saved_answers WHERE knowledge_base_id = ?", (selected,),
        ).fetchone()[0] == 0


def test_history_migration_preserves_existing_knowledge_base_and_page(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    with connect(path) as db:
        db.executescript("""
            CREATE TABLE knowledge_bases (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                source_id TEXT NOT NULL,
                source_url TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE pages (
                id INTEGER PRIMARY KEY,
                knowledge_base_id INTEGER NOT NULL REFERENCES knowledge_bases(id),
                url TEXT NOT NULL,
                title TEXT NOT NULL,
                markdown TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (knowledge_base_id, url)
            );
            CREATE VIRTUAL TABLE page_search USING fts5(title, markdown);
            INSERT INTO knowledge_bases (id, name, source_id)
            VALUES (12, 'Legacy docs', 'sample-docs');
        """)
        save_page(db, 12, Page(EXPECTED_URL, "Legacy page", EXPECTED_PASSAGE))

    with TestClient(create_app(path)) as client:
        bases = client.get("/api/knowledge-bases").json()
        assert [(base["id"], base["name"]) for base in bases] == [(12, "Legacy docs")]
        response = client.get("/api/knowledge-bases/12/pages/1")
        assert response.status_code == 200
        assert response.json()["markdown"] == EXPECTED_PASSAGE
        assert response.json()["title"] == "Legacy page"
        response = history(client, 12)
        assert response.status_code == 200
        assert response.json() == []


def test_history_keyword_search_checks_older_questions_and_stays_in_base(tmp_path):
    path = tmp_path / "search-history.sqlite3"
    with TestClient(create_app(path)) as client:
        first, second = [
            client.post("/api/knowledge-bases", json={"name": name, "source_id": "sample-docs"}).json()["id"]
            for name in ("Local", "Other")
        ]
        question = "How does Éclair retry at 100%?"
        with connect(path) as db:
            db.executemany("""
                INSERT INTO saved_answers (knowledge_base_id, question, status, sources_json)
                VALUES (?, ?, 'insufficient_evidence', '[]')
            """, [(first, question)] + [(first, f"Retry policy {n}") for n in range(51)] + [(second, question)])

        url = f"/api/knowledge-bases/{first}/answers"
        assert question not in {row["question"] for row in client.get(url).json()}
        response = client.get(url, params={"q": "  RETRY   éclair 100%  "})
        assert response.status_code == 200
        assert [row["question"] for row in response.json()] == [question]
        assert client.get(url, params={"q": "retry _"}).json() == []
        assert client.get(url, params={"q": "x" * 201}).status_code == 422
