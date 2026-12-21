"""Unit tests for the web service. Calls to the other services are replaced by fakes."""
import pytest
import requests

import app as web


class FakeResponse:
    def __init__(self, status_code, body=None):
        self.status_code = status_code
        self.ok = status_code < 400
        self._body = body or {}

    def json(self):
        return self._body


class FakeBackend:
    """Answers every call with self.reply and records it in self.calls."""

    def __init__(self):
        self.reply = FakeResponse(200)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        return self.reply


@pytest.fixture
def client():
    return web.app.test_client()


@pytest.fixture
def backend(monkeypatch):
    fake = FakeBackend()
    monkeypatch.setattr(web.requests, "request", fake.request)
    return fake


def sign_in(client):
    with client.session_transaction() as sess:
        sess["token"] = "abc"
        sess["username"] = "sara"


def test_home_redirects_to_login_when_signed_out(client):
    resp = client.get("/")
    assert resp.status_code == 302
    assert resp.location.endswith("/login")


def test_login_stores_token_and_opens_dashboard(client, backend):
    backend.reply = FakeResponse(200, {"token": "abc", "username": "sara"})
    resp = client.post("/login", data={"username": "sara", "password": "secret1"})
    assert resp.status_code == 302
    with client.session_transaction() as sess:
        assert sess["token"] == "abc"


def test_login_shows_error(client, backend):
    backend.reply = FakeResponse(401, {"error": "Wrong username or password."})
    resp = client.post("/login", data={"username": "sara", "password": "x"})
    assert b"Wrong username or password." in resp.data


def test_dashboard_lists_tasks_and_forwards_token(client, backend):
    sign_in(client)
    backend.reply = FakeResponse(200, {"tasks": [
        {"id": 1, "title": "<b>Read</b>", "course": "PDC", "due_date": None, "done": False}]})
    page = client.get("/").data
    assert b"&lt;b&gt;Read&lt;/b&gt;" in page
    assert backend.calls[0][2]["headers"]["Authorization"] == "Bearer abc"


def test_expired_session_goes_back_to_login(client, backend):
    sign_in(client)
    backend.reply = FakeResponse(401, {"error": "Please sign in again."})
    assert client.get("/").location.endswith("/login")


def test_delete_calls_task_service(client, backend):
    sign_in(client)
    backend.reply = FakeResponse(204)
    client.post("/tasks/9/delete")
    assert backend.calls[0][0] == "DELETE"
    assert backend.calls[0][1].endswith("/tasks/9")


def test_backend_outage_shows_friendly_page(client, monkeypatch):
    def down(*args, **kwargs):
        raise requests.ConnectionError()

    monkeypatch.setattr(web.requests, "request", down)
    sign_in(client)
    resp = client.get("/")
    assert resp.status_code == 503
    assert b"temporarily unavailable" in resp.data


def test_footer_shows_version(client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "42")
    assert b"v42" in client.get("/login").data
