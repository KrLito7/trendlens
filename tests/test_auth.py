"""Authentication API tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_register_login_and_me(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={"username": "kirito", "email": "kirito@example.com", "password": "password123"},
    )
    assert reg.status_code == 201
    reg_body = reg.json()
    assert reg_body["access_token"]
    assert reg_body["token_type"] == "bearer"
    assert reg_body["user"]["username"] == "kirito"
    assert "password_hash" not in reg_body["user"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {reg_body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "kirito"

    login = client.post(
        "/api/auth/login",
        json={"username": "kirito", "password": "password123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_duplicate_register_returns_409(client: TestClient) -> None:
    payload = {"username": "alice", "email": "", "password": "password123"}
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/auth/register", json=payload)
    assert second.status_code == 409


def test_invalid_login_returns_401(client: TestClient) -> None:
    client.post(
        "/api/auth/register",
        json={"username": "bob", "email": "", "password": "password123"},
    )

    bad_pw = client.post(
        "/api/auth/login",
        json={"username": "bob", "password": "wrong-password"},
    )
    assert bad_pw.status_code == 401

    missing_user = client.post(
        "/api/auth/login",
        json={"username": "ghost", "password": "password123"},
    )
    assert missing_user.status_code == 401


def test_me_requires_valid_bearer_token(client: TestClient) -> None:
    no_auth = client.get("/api/auth/me")
    assert no_auth.status_code == 401

    bad_auth = client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.token.here"})
    assert bad_auth.status_code == 401
