from fastapi.testclient import TestClient

from docweft.database import connect
from docweft.main import create_app


def create_kb(client, name="Atlas docs"):
    result = client.post("/api/knowledge-bases", json={"name": name, "source_id": "sample-docs"})
    assert result.status_code == 201
    return result.json()["id"]


def test_crawl_and_view_pages_with_isolation(tmp_path):
    path = tmp_path / "test.sqlite3"
    with TestClient(create_app(path)) as client:
        kb_id = create_kb(client)
        other_id = create_kb(client, "Other docs")
        root = f"/api/knowledge-bases/{kb_id}"
        assert client.get(f"{root}/pages").json() == []
        for _ in range(2):
            queued = client.post(f"{root}/crawls")
            assert queued.status_code == 202
            run = client.get(f"/api/crawls/{queued.json()['id']}").json()
            assert (run["status"], run["pages_saved"]) == ("completed", 4)
        pages = client.get(f"{root}/pages").json()
        assert [p["title"] for p in pages] == ["Atlas SDK", "Quickstart", "Retry policy", "Job API"]
        page_id = pages[1]["id"]
        detail = client.get(f"{root}/pages/{page_id}").json()
        assert "AtlasClient" in detail["markdown"] and "```" in detail["markdown"]
        assert client.get(f"/api/knowledge-bases/{other_id}/pages").json() == []
        assert client.get(f"/api/knowledge-bases/{other_id}/pages/{page_id}").status_code == 404

    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM page_search").fetchone()[0] == 4
        assert db.execute("SELECT count(*) FROM page_search WHERE page_search MATCH 'transient'").fetchone()[0] >= 1


def test_reject_unconfigured_source(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as client:
        response = client.post("/api/knowledge-bases", json={"name": "Unknown", "source_id": "other"})
        assert response.status_code == 422
        assert client.get("/api/knowledge-bases").json() == []


def test_duplicate_crawl_and_interrupted_restart(tmp_path):
    path = tmp_path / "test.sqlite3"
    with TestClient(create_app(path)) as client:
        kb_id = create_kb(client)
        with connect(path) as db:
            db.execute("INSERT INTO crawls (knowledge_base_id, status) VALUES (?, 'running')", (kb_id,))
        assert client.post(f"/api/knowledge-bases/{kb_id}/crawls").status_code == 409

    with TestClient(create_app(path)) as client:
        base = f"/api/knowledge-bases/{kb_id}/crawls"
        assert client.get(f"{base}/latest").json()["status"] == "interrupted"
        assert client.post(base).status_code == 202
        assert client.get(f"{base}/latest").json()["status"] == "completed"


def test_delete_removes_crawl_and_search_data_without_reusing_bookmark(tmp_path):
    path = tmp_path / "test.sqlite3"
    with TestClient(create_app(path)) as client:
        retained = create_kb(client, "Keep these docs")
        removed = create_kb(client, "Remove these docs")
        for kb_id in (retained, removed):
            result = client.post(f"/api/knowledge-bases/{kb_id}/crawls")
            assert result.status_code == 202
        removed_run = result.json()["id"]
        endpoint = f"/api/knowledge-bases/{removed}"
        removed_pages = client.get(f"{endpoint}/pages").json()
        page_id = removed_pages[0]["id"]
        response = client.delete(endpoint)
        assert response.status_code == 204 and response.content == b""
        assert client.get(f"{endpoint}/pages/{page_id}").status_code == 404
        assert client.get(f"/api/crawls/{removed_run}").status_code == 404
        assert client.post(f"{endpoint}/crawls").status_code == 404
        assert client.delete(endpoint).status_code == 404
        assert [item["id"] for item in client.get("/api/knowledge-bases").json()] == [retained]
        assert len(client.get(f"/api/knowledge-bases/{retained}/pages").json()) == 4
        assert create_kb(client, "New docs") > removed

    with connect(path) as db:
        assert db.execute("SELECT count(*) FROM page_search").fetchone()[0] == 4
        for page in removed_pages:
            assert db.execute("SELECT 1 FROM page_search WHERE rowid = ?", (page["id"],)).fetchone() is None


def test_delete_is_blocked_during_active_crawl(tmp_path):
    path = tmp_path / "test.sqlite3"
    with TestClient(create_app(path)) as client:
        kb_id = create_kb(client)
        with connect(path) as db:
            db.execute("INSERT INTO crawls (knowledge_base_id, status) VALUES (?, 'running')", (kb_id,))
        resource = f"/api/knowledge-bases/{kb_id}"
        assert client.delete(resource).status_code == 409
        assert client.get(f"{resource}/crawls/latest").json()["status"] == "running"


def test_cross_site_delete_is_rejected(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as client:
        kb_id = create_kb(client)
        response = client.delete(f"/api/knowledge-bases/{kb_id}", headers={"Sec-Fetch-Site": "cross-site"})
        assert response.status_code == 403
        assert len(client.get("/api/knowledge-bases").json()) == 1


def test_rename_persists_and_rejects_invalid_names(tmp_path):
    path = tmp_path / "rename.sqlite3"
    with TestClient(create_app(path)) as client:
        created = client.post("/api/knowledge-bases", json={"name": "Original", "source_id": "sample-docs"})
        base_id = created.json()["id"]
        endpoint = f"/api/knowledge-bases/{base_id}"
        result = client.patch(endpoint, json={"name": "  Updated guide  "})
        assert result.status_code == 200
        assert result.json() == {"id": base_id, "name": "Updated guide"}
        assert client.patch(endpoint, json={"name": " "}).status_code == 422
        assert client.patch(endpoint, json={"name": "x" * 81}).status_code == 422
        assert client.patch(endpoint, json={"name": "Blocked"}, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert client.patch("/api/knowledge-bases/999", json={"name": "Missing"}).status_code == 404
    with TestClient(create_app(path)) as client:
        assert client.get("/api/knowledge-bases").json()[0]["name"] == "Updated guide"
