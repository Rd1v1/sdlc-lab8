"""A local notes site backed by PostgreSQL."""

from pathlib import Path

import psycopg
from flask import Flask, jsonify, redirect, render_template, request, url_for
from psycopg.rows import dict_row

app = Flask(__name__)
app.config.update(TRUSTED_HOSTS=["localhost", "127.0.0.1"], MAX_CONTENT_LENGTH=4096)


def connect():
    password = Path("/run/secrets/app_password").read_text(encoding="utf-8").strip()
    return psycopg.connect(
        host="db", dbname="lab8", user="lab8_app", password=password,
        connect_timeout=3, row_factory=dict_row,
    )


@app.after_request
def secure_headers(response):
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    with connect() as db:
        notes = db.execute("SELECT id, body FROM notes ORDER BY id DESC LIMIT 25").fetchall()
    return render_template("index.html", notes=notes)


@app.post("/notes")
def add_note():
    # Browser submissions come from the local index page.
    if request.headers.get("Origin") != request.host_url.rstrip("/"):
        return jsonify(error="Invalid request origin."), 403
    body = request.form.get("body", "").strip()
    if not 1 <= len(body) <= 240:
        return jsonify(error="A note must have 1 to 240 characters."), 400
    with connect() as db:
        db.execute("INSERT INTO notes(body) VALUES (%s)", (body,))
    return redirect(url_for("index"), code=303)


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT id FROM notes LIMIT 0")
    return jsonify(status="ok")


@app.errorhandler(psycopg.Error)
def database_error(error):
    app.logger.error("Database operation failed: %s", type(error).__name__)
    return jsonify(error="Database unavailable."), 503
