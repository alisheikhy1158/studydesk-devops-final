"""Unit tests for the task service. Auth service and database are replaced by fakes."""
from datetime import date

import pytest
import requests

import app as tasks


class FakeResponse:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self._body = body or {}

    def json(self):
        return self._body


@pytest.fixture
def client():
    return tasks.app.test_client()


@pytest.fixture
def signed_in(monkeypatch):
    monkeypatch.setattr(
        tasks.requests, "get", lambda *a, **k: FakeResponse(200, {"id": 5, "username": "sara"})
    )


def test_request_without_valid_token_is_rejected(client, monkeypatch):
    monkeypatch.setattr(tasks.requests, "get", lambda *a, **k: FakeResponse(401))
    assert client.get("/tasks").status_code == 401


def test_auth_service_outage_returns_503(client, monkeypatch):
    def down(*args, **kwargs):
        raise requests.ConnectionError()

    monkeypatch.setattr(tasks.requests, "get", down)
    assert client.get("/tasks").status_code == 503


def test_list_returns_only_the_callers_tasks(client, signed_in, monkeypatch):
    seen = {}

    def fake_fetch(sql, args):
        seen["args"] = args
        return [{"id": 1, "title": "Read", "course": "PDC",
                 "due_date": date(2026, 12, 22), "done": 0}]

    monkeypatch.setattr(tasks.db, "fetch_all", fake_fetch)
    body = client.get("/tasks").json
    assert seen["args"] == (5,)
    assert body["tasks"] == [{"id": 1, "title": "Read", "course": "PDC",
                              "due_date": "2026-12-22", "done": False}]


def test_create_task(client, signed_in, monkeypatch):
    seen = {}

    def fake_execute(sql, args):
        seen["args"] = args
        return 1, 42

    monkeypatch.setattr(tasks.db, "execute", fake_execute)
    resp = client.post("/tasks", json={"title": " Lab ", "course": "PDC",
                                       "due_date": "2026-12-22"})
    assert resp.status_code == 201
    assert resp.json["id"] == 42
    assert seen["args"] == (5, "Lab", "PDC", date(2026, 12, 22))


@pytest.mark.parametrize("body", [
    {"title": "  "}, {"title": "x" * 121}, {"title": "ok", "due_date": "tomorrow"},
])
def test_create_rejects_bad_input(client, signed_in, body):
    assert client.post("/tasks", json=body).status_code == 400


@pytest.mark.parametrize("affected,expected", [(1, 200), (0, 404)])
def test_toggle(client, signed_in, monkeypatch, affected, expected):
    monkeypatch.setattr(tasks.db, "execute", lambda sql, args: (affected, 0))
    assert client.post("/tasks/1/toggle").status_code == expected


@pytest.mark.parametrize("affected,expected", [(1, 204), (0, 404)])
def test_delete(client, signed_in, monkeypatch, affected, expected):
    monkeypatch.setattr(tasks.db, "execute", lambda sql, args: (affected, 0))
    assert client.delete("/tasks/1").status_code == expected
