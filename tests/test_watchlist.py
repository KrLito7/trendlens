"""Watchlist and Markdown study notes CRUD + per-user isolation tests."""

from __future__ import annotations

from typing import Dict

from fastapi.testclient import TestClient


def _auth_headers(client: TestClient, username: str) -> Dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={"username": username, "email": f"{username}@example.com", "password": "password123"},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_watchlist_and_notes_crud_lifecycle(client: TestClient) -> None:
    headers = _auth_headers(client, "user_alpha")

    add = client.post(
        "/api/watchlist",
        headers=headers,
        json={"repo_full_name": "browser-use/browser-use", "study_status": "todo"},
    )
    assert add.status_code == 201
    item_id = add.json()["item"]["id"]

    listing = client.get("/api/watchlist", headers=headers)
    assert listing.status_code == 200
    assert len(listing.json()["items"]) == 1

    bad_status = client.patch(
        f"/api/watchlist/{item_id}",
        headers=headers,
        json={"study_status": "unknown_status"},
    )
    assert bad_status.status_code == 400

    upd = client.patch(
        f"/api/watchlist/{item_id}",
        headers=headers,
        json={"study_status": "reading"},
    )
    assert upd.status_code == 200
    assert upd.json()["item"]["study_status"] == "reading"

    note_create = client.post(
        f"/api/watchlist/{item_id}/notes",
        headers=headers,
        json={"title": "DOM 索引机制", "content_md": "## Notes\n- Inspect Playwright action registry"},
    )
    assert note_create.status_code == 201
    note_id = note_create.json()["note"]["id"]

    note_list = client.get(f"/api/watchlist/{item_id}/notes", headers=headers)
    assert note_list.status_code == 200
    assert len(note_list.json()["items"]) == 1

    note_edit = client.patch(
        f"/api/notes/{note_id}",
        headers=headers,
        json={"title": "DOM 索引机制 v2", "content_md": "Updated findings"},
    )
    assert note_edit.status_code == 200
    assert note_edit.json()["note"]["title"] == "DOM 索引机制 v2"

    note_del = client.delete(f"/api/notes/{note_id}", headers=headers)
    assert note_del.status_code == 200

    item_del = client.delete(f"/api/watchlist/{item_id}", headers=headers)
    assert item_del.status_code == 200
    assert client.get(f"/api/watchlist/{item_id}/notes", headers=headers).status_code == 404


def test_watchlist_and_notes_isolated_across_users(client: TestClient) -> None:
    headers_a = _auth_headers(client, "owner_a")
    headers_b = _auth_headers(client, "intruder_b")

    add = client.post(
        "/api/watchlist",
        headers=headers_a,
        json={"repo_full_name": "vllm-project/vllm", "study_status": "reading"},
    )
    assert add.status_code == 201
    item_id = add.json()["item"]["id"]

    note = client.post(
        f"/api/watchlist/{item_id}/notes",
        headers=headers_a,
        json={"title": "PagedAttention", "content_md": "Private architecture notes"},
    )
    assert note.status_code == 201
    note_id = note.json()["note"]["id"]

    # User B must not see or mutate User A's watchlist or notes
    assert client.get("/api/watchlist", headers=headers_b).json()["items"] == []
    assert client.patch(
        f"/api/watchlist/{item_id}", headers=headers_b, json={"study_status": "mastered"}
    ).status_code == 404
    assert client.delete(f"/api/watchlist/{item_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/watchlist/{item_id}/notes", headers=headers_b).status_code == 404
    assert client.post(
        f"/api/watchlist/{item_id}/notes",
        headers=headers_b,
        json={"title": "Hijack", "content_md": "Should fail"},
    ).status_code == 404
    assert client.patch(
        f"/api/notes/{note_id}",
        headers=headers_b,
        json={"title": "Hijack", "content_md": "Should fail"},
    ).status_code == 404
    assert client.delete(f"/api/notes/{note_id}", headers=headers_b).status_code == 404


def test_watchlist_missing_repo_and_unauthenticated(client: TestClient) -> None:
    assert client.get("/api/watchlist").status_code == 401

    headers = _auth_headers(client, "user_gamma")
    missing = client.post(
        "/api/watchlist",
        headers=headers,
        json={"repo_full_name": "nobody/not-seeded-yet", "study_status": "todo"},
    )
    assert missing.status_code == 404
