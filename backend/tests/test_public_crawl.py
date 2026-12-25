import socket
import sqlite3

from fastapi.testclient import TestClient
import pytest

from docweft import public_crawl
from docweft.main import create_app
from docweft.public_crawl import CrawlError, Response, normalize_root, public_addresses

ROOT = "https://docs.example.com/guide/"


def test_public_url_crawls_in_scope_and_respects_robots(tmp_path, monkeypatch):
    replies = {
        "https://docs.example.com/robots.txt": Response(200, {}, b"User-agent: *\nDisallow: /guide/private*"),
        ROOT: Response(200, {}, b"""
            <main><h1>Guide</h1><a href="intro">Intro</a>
            <a href="private-notes">Private</a><a href="/other">Other</a>
            <a href="https://different.example.com/">External</a></main>
        """),
        ROOT + "intro": Response(200, {}, b"<h1>Intro</h1><p>Try it here.</p>"),
    }
    fetched = []

    def fetch(url, **_options):
        fetched.append(url)
        return replies[url]

    monkeypatch.setattr(public_crawl, "fetch_once", fetch)
    monkeypatch.setattr(public_crawl.time, "sleep", lambda _: None)
    with TestClient(create_app(tmp_path / "test.sqlite3")) as client:
        reply = client.post("/api/knowledge-bases", json={"name": "Guide", "source_url": ROOT})
        assert reply.status_code == 201
        kb = reply.json()
        assert kb["source_url"] == ROOT
        endpoint = f"/api/knowledge-bases/{kb['id']}"
        run = client.post(endpoint + "/crawls")
        assert run.status_code == 202
        state = client.get(endpoint + "/crawls/latest").json()
        assert (state["status"], state["pages_saved"]) == ("completed", 2)
        assert [page["title"] for page in client.get(endpoint + "/pages").json()] == ["Guide", "Intro"]
    assert fetched == list(replies)


def test_redirect_outside_section_is_not_fetched(monkeypatch):
    calls = []

    def fetch(url, **_options):
        calls.append(url)
        if url.endswith("/robots.txt"):
            return Response(404, {}, b"")
        return Response(302, {"location": ROOT.replace("/guide/", "/other/")}, b"")

    monkeypatch.setattr(public_crawl, "fetch_once", fetch)
    monkeypatch.setattr(public_crawl.time, "sleep", lambda _: None)
    with pytest.raises(CrawlError, match="outside"):
        list(public_crawl.crawl_public_pages(ROOT))
    assert calls == ["https://docs.example.com/robots.txt", ROOT]


def test_private_dns_result_prevents_connection(monkeypatch):
    def resolve(*_args, **_kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", 443)),
        ]
    monkeypatch.setattr(socket, "getaddrinfo", resolve)
    with pytest.raises(CrawlError, match="network address"):
        public_addresses("docs.example.com")


@pytest.mark.parametrize("url", [
    "http://docs.example.com/",
    "https://127.0.0.1/",
    "https://docs.example.com:8443/",
    "https://someone@docs.example.com/",
    "https://docs.example.com/guide/%2e%2e/admin",
])
def test_reject_unsupported_url(url):
    with pytest.raises(CrawlError):
        normalize_root(url)


def test_existing_sample_database_is_upgraded(tmp_path):
    path = tmp_path / "existing.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE knowledge_bases (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, source_id TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("INSERT INTO knowledge_bases (name, source_id) VALUES ('Existing', 'sample-docs')")
    with TestClient(create_app(path)) as client:
        assert client.get("/api/knowledge-bases").json()[0]["source_url"] is None
        assert client.post("/api/knowledge-bases/1/crawls").status_code == 202
        assert len(client.get("/api/knowledge-bases/1/pages").json()) == 4


def test_dns64_alias_is_skipped_when_matching_public_ipv4_exists(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_args, **_kwargs: [
        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("64:ff9b::5db8:d822", 443, 0, 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
    ])
    assert public_addresses("docs.example.com") == ["93.184.216.34"]


def test_dns64_alias_requires_matching_ipv4_record(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *_args, **_kwargs: [
        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("64:ff9b::5db8:d822", 443, 0, 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.35", 443)),
    ])
    with pytest.raises(CrawlError, match="network address"):
        public_addresses("docs.example.com")
