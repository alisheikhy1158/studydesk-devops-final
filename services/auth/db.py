"""Small MySQL helper. One short-lived connection per query."""
import os

import pymysql


def connect():
    return pymysql.connect(
        host=os.environ.get("DB_HOST", "mysql"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=os.environ.get("DB_USER", "studydesk"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME"),
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=5,
    )


def fetch_all(sql, args=()):
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()
    finally:
        conn.close()


def fetch_one(sql, args=()):
    rows = fetch_all(sql, args)
    return rows[0] if rows else None


def execute(sql, args=()):
    """Run a write. Returns (affected_rows, last_insert_id)."""
    conn = connect()
    try:
        with conn.cursor() as cur:
            affected = cur.execute(sql, args)
            return affected, cur.lastrowid
    finally:
        conn.close()
