"""Unit tests for the auth service. The database is replaced by a fake."""
import pymysql
import pytest
from werkzeug.security import generate_password_hash

import app as auth


@pytest.fixture
def client():
    return auth.app.test_client()


def test_register_creates_user_with_hashed_password(client, monkeypatch):
    saved = {}

    def fake_execute(sql, args):
        saved["args"] = args
        return 1, 7

    monkeypatch.setattr(auth.db, "execute", fake_execute)
    resp = client.post("/register", json={"username": "sara", "password": "secret1"})
    assert resp.status_code == 201
    assert resp.json == {"id": 7, "username": "sara"}
    assert saved["args"][1] != "secret1"


@pytest.mark.parametrize("username,password", [("ab", "secret1"), ("sara", "123"), ("", "")])
def test_register_rejects_bad_input(client, username, password):
    resp = client.post("/register", json={"username": username, "password": password})
    assert resp.status_code == 400


def test_register_rejects_duplicate(client, monkeypatch):
    def duplicate(sql, args):
        raise pymysql.err.IntegrityError(1062, "Duplicate entry")

    monkeypatch.setattr(auth.db, "execute", duplicate)
    resp = client.post("/register", json={"username": "sara", "password": "secret1"})
    assert resp.status_code == 409


def test_login_token_is_accepted_by_verify(client, monkeypatch):
    user = {"id": 3, "username": "sara", "password_hash": generate_password_hash("secret1")}
    monkeypatch.setattr(auth.db, "fetch_one", lambda sql, args: user)
    token = client.post("/login", json={"username": "sara", "password": "secret1"}).json["token"]
    resp = client.get("/verify", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json == {"id": 3, "username": "sara"}


def test_login_rejects_wrong_password(client, monkeypatch):
    user = {"id": 3, "username": "sara", "password_hash": generate_password_hash("secret1")}
    monkeypatch.setattr(auth.db, "fetch_one", lambda sql, args: user)
    assert client.post("/login", json={"username": "sara", "password": "no"}).status_code == 401


def test_verify_rejects_forged_token(client):
    resp = client.get("/verify", headers={"Authorization": "Bearer forged"})
    assert resp.status_code == 401


def test_ready_reports_database_outage(client, monkeypatch):
    def down(sql):
        raise pymysql.err.OperationalError(2003, "refused")

    monkeypatch.setattr(auth.db, "execute", down)
    assert client.get("/ready").status_code == 503


def test_metrics_are_exposed(client):
    client.get("/verify")
    assert b"flask_http_request_duration_seconds" in client.get("/metrics").data
