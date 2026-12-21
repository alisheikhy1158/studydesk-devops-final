"""Task service: stores each student's tasks. Asks the auth service who is calling."""
import os
from datetime import date
from functools import wraps

import pymysql
import requests
from flask import Flask, g, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics

import db

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint", excluded_paths=["/health", "/ready"])

AUTH_URL = os.environ.get("AUTH_URL", "http://auth-service:5000")

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(120) NOT NULL,
    course VARCHAR(60) NOT NULL DEFAULT '',
    due_date DATE NULL,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_tasks_user (user_id)
)
"""


def login_required(view):
    """Verify the caller's token with the auth service before running the view."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        header = {"Authorization": request.headers.get("Authorization", "")}
        try:
            resp = requests.get(f"{AUTH_URL}/verify", headers=header, timeout=5)
        except requests.RequestException:
            return jsonify(error="Auth service is unavailable."), 503
        if resp.status_code == 401:
            return jsonify(error="Please sign in again."), 401
        if resp.status_code != 200:
            return jsonify(error="Auth service is unavailable."), 503
        g.user_id = resp.json()["id"]
        return view(*args, **kwargs)
    return wrapper


def to_json(row):
    due = row["due_date"]
    return {
        "id": row["id"],
        "title": row["title"],
        "course": row["course"],
        "due_date": due.isoformat() if due else None,
        "done": bool(row["done"]),
    }


@app.get("/tasks")
@login_required
def list_tasks():
    rows = db.fetch_all(
        "SELECT id, title, course, due_date, done FROM tasks WHERE user_id = %s "
        "ORDER BY done, due_date IS NULL, due_date, id DESC LIMIT 200",
        (g.user_id,),
    )
    return jsonify(tasks=[to_json(r) for r in rows])


@app.post("/tasks")
@login_required
def create_task():
    body = request.get_json(silent=True) or {}
    title = str(body.get("title") or "").strip()
    course = str(body.get("course") or "").strip()
    due = body.get("due_date") or None
    if not title:
        return jsonify(error="Title is required."), 400
    if len(title) > 120 or len(course) > 60:
        return jsonify(error="Title or course is too long."), 400
    if due:
        try:
            due = date.fromisoformat(str(due))
        except ValueError:
            return jsonify(error="Due date is not valid."), 400
    _, task_id = db.execute(
        "INSERT INTO tasks (user_id, title, course, due_date) VALUES (%s, %s, %s, %s)",
        (g.user_id, title, course, due),
    )
    return jsonify(id=task_id), 201


@app.post("/tasks/<int:task_id>/toggle")
@login_required
def toggle_task(task_id):
    changed, _ = db.execute(
        "UPDATE tasks SET done = NOT done WHERE id = %s AND user_id = %s", (task_id, g.user_id)
    )
    return (jsonify(id=task_id), 200) if changed else (jsonify(error="Task not found."), 404)


@app.delete("/tasks/<int:task_id>")
@login_required
def delete_task(task_id):
    changed, _ = db.execute(
        "DELETE FROM tasks WHERE id = %s AND user_id = %s", (task_id, g.user_id)
    )
    return ("", 204) if changed else (jsonify(error="Task not found."), 404)


@app.get("/health")
def health():
    """Liveness: the process is able to answer."""
    return jsonify(status="ok", service="tasks")


@app.get("/ready")
def ready():
    """Readiness: the database is reachable and the table exists."""
    try:
        db.execute(SCHEMA)
    except pymysql.MySQLError:
        return jsonify(status="unavailable", database="unreachable"), 503
    return jsonify(status="ready")
