"""Web service: the StudyDesk user interface. Holds no data of its own."""
import os
import socket

import requests
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from prometheus_flask_exporter import PrometheusMetrics

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
metrics = PrometheusMetrics(app, group_by="endpoint", excluded_paths=["/health", "/ready"])

AUTH_URL = os.environ.get("AUTH_URL", "http://auth-service:5000")
TASKS_URL = os.environ.get("TASKS_URL", "http://task-service:5000")


class ServiceDown(Exception):
    """A backend service did not answer, or answered with a server error."""


def call(method, url, **kwargs):
    """Call a backend service with the signed-in user's token."""
    headers = {"Authorization": f"Bearer {session.get('token', '')}"}
    try:
        resp = requests.request(method, url, headers=headers, timeout=10, **kwargs)
    except requests.RequestException as err:
        raise ServiceDown(url) from err
    if resp.status_code >= 500:
        raise ServiceDown(url)
    return resp


@app.errorhandler(ServiceDown)
def service_down(_err):
    return render_template("unavailable.html"), 503


@app.context_processor
def footer_info():
    return {"version": os.environ.get("APP_VERSION", "dev"), "pod": socket.gethostname()}


def after_task_call(resp, success):
    """Shared ending for every task action: expired session, error or success."""
    if resp.status_code == 401:
        session.clear()
        flash("Please sign in again.", "error")
        return redirect(url_for("login"))
    if resp.ok:
        flash(success, "success")
    else:
        flash(resp.json()["error"], "error")
    return redirect(url_for("index"))


@app.get("/")
def index():
    if "token" not in session:
        return redirect(url_for("login"))
    resp = call("GET", f"{TASKS_URL}/tasks")
    if resp.status_code == 401:
        session.clear()
        return redirect(url_for("login"))
    tasks = resp.json()["tasks"]
    done = sum(t["done"] for t in tasks)
    return render_template("index.html", tasks=tasks, done=done, pending=len(tasks) - done)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        body = {k: request.form.get(k, "") for k in ("username", "password")}
        resp = call("POST", f"{AUTH_URL}/register", json=body)
        if resp.status_code == 201:
            flash("Account created. You can sign in now.", "success")
            return redirect(url_for("login"))
        flash(resp.json()["error"], "error")
    return render_template("account.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        body = {k: request.form.get(k, "") for k in ("username", "password")}
        resp = call("POST", f"{AUTH_URL}/login", json=body)
        if resp.ok:
            session["token"] = resp.json()["token"]
            session["username"] = resp.json()["username"]
            return redirect(url_for("index"))
        flash(resp.json()["error"], "error")
    return render_template("account.html", mode="login")


@app.post("/logout")
def logout():
    session.clear()
    flash("You are signed out.", "success")
    return redirect(url_for("login"))


@app.post("/tasks")
def add_task():
    body = {k: request.form.get(k, "") for k in ("title", "course", "due_date")}
    return after_task_call(call("POST", f"{TASKS_URL}/tasks", json=body), "Task added.")


@app.post("/tasks/<int:task_id>/toggle")
def toggle_task(task_id):
    return after_task_call(call("POST", f"{TASKS_URL}/tasks/{task_id}/toggle"), "Task updated.")


@app.post("/tasks/<int:task_id>/delete")
def delete_task(task_id):
    return after_task_call(call("DELETE", f"{TASKS_URL}/tasks/{task_id}"), "Task deleted.")


@app.get("/health")
def health():
    """Liveness: the process is able to answer."""
    return jsonify(status="ok", service="web")


@app.get("/ready")
def ready():
    """End-to-end check used by the pipeline: both backends and the database work."""
    for url in (AUTH_URL, TASKS_URL):
        if call("GET", f"{url}/ready").status_code != 200:
            raise ServiceDown(url)
    return jsonify(status="ready")
