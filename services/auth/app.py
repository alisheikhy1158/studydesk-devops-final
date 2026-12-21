"""Auth service: registers users, signs them in and verifies their tokens."""
import os

import pymysql
from flask import Flask, jsonify, request
from itsdangerous import BadSignature, URLSafeTimedSerializer
from prometheus_flask_exporter import PrometheusMetrics
from werkzeug.security import check_password_hash, generate_password_hash

import db

app = Flask(__name__)
metrics = PrometheusMetrics(app, group_by="endpoint", excluded_paths=["/health", "/ready"])

TOKEN_MAX_AGE = 8 * 3600
signer = URLSafeTimedSerializer(os.environ.get("SECRET_KEY", "dev-only"), salt="auth-token")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"""


def read_credentials():
    body = request.get_json(silent=True) or {}
    return str(body.get("username", "")).strip(), str(body.get("password", ""))


@app.post("/register")
def register():
    username, password = read_credentials()
    if not 3 <= len(username) <= 50:
        return jsonify(error="Username must be 3 to 50 characters."), 400
    if len(password) < 6:
        return jsonify(error="Password must be at least 6 characters."), 400
    try:
        _, user_id = db.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
            (username, generate_password_hash(password)),
        )
    except pymysql.err.IntegrityError:
        return jsonify(error="That username is already taken."), 409
    return jsonify(id=user_id, username=username), 201


@app.post("/login")
def login():
    username, password = read_credentials()
    user = db.fetch_one(
        "SELECT id, username, password_hash FROM users WHERE username = %s", (username,)
    )
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Wrong username or password."), 401
    token = signer.dumps({"id": user["id"], "username": user["username"]})
    return jsonify(token=token, username=user["username"])


@app.get("/verify")
def verify():
    """Called by the task service on every request it receives."""
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        return jsonify(signer.loads(token, max_age=TOKEN_MAX_AGE))
    except BadSignature:
        return jsonify(error="Invalid or expired token."), 401


@app.get("/health")
def health():
    """Liveness: the process is able to answer."""
    return jsonify(status="ok", service="auth")


@app.get("/ready")
def ready():
    """Readiness: the database is reachable and the table exists."""
    try:
        db.execute(SCHEMA)
    except pymysql.MySQLError:
        return jsonify(status="unavailable", database="unreachable"), 503
    return jsonify(status="ready")
