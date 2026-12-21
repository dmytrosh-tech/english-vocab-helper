import sqlite3
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, url_for

try:
    from src.ai_service import AiServiceError, generate_word_card
except ImportError:
    from ai_service import AiServiceError, generate_word_card


app = Flask(__name__)

DATABASE_PATH = Path(__file__).resolve().parent / "wordmate.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS words (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                english_word TEXT NOT NULL,
                translation TEXT NOT NULL,
                example_sentence TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def validate_word(form):
    english_word = form.get("english_word", "").strip()
    translation = form.get("translation", "").strip()
    example_sentence = form.get("example_sentence", "").strip()

    if not english_word or not translation:
        return None, "English word and translation are required."

    return {
        "english_word": english_word,
        "translation": translation,
        "example_sentence": example_sentence,
    }, None


init_db()


@app.route("/")
def home():
    with get_connection() as connection:
        words = connection.execute(
            "SELECT * FROM words ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return render_template("index.html", words=words)


@app.route("/add", methods=["POST"])
def add_word():
    word, error = validate_word(request.form)
    if error:
        with get_connection() as connection:
            words = connection.execute(
                "SELECT * FROM words ORDER BY created_at DESC, id DESC"
            ).fetchall()
        return render_template("index.html", words=words, error=error), 400

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO words (english_word, translation, example_sentence)
            VALUES (?, ?, ?)
            """,
            (word["english_word"], word["translation"], word["example_sentence"]),
        )

    return redirect(url_for("home"))


@app.route("/edit/<int:word_id>", methods=["GET", "POST"])
def edit_word(word_id):
    with get_connection() as connection:
        word = connection.execute(
            "SELECT * FROM words WHERE id = ?", (word_id,)
        ).fetchone()

    if word is None:
        return "Word not found", 404

    if request.method == "POST":
        updated_word, error = validate_word(request.form)
        if error:
            return render_template("index.html", words=[], word=word, error=error), 400

        with get_connection() as connection:
            connection.execute(
                """
                UPDATE words
                SET english_word = ?, translation = ?, example_sentence = ?
                WHERE id = ?
                """,
                (
                    updated_word["english_word"],
                    updated_word["translation"],
                    updated_word["example_sentence"],
                    word_id,
                ),
            )
        return redirect(url_for("home"))

    with get_connection() as connection:
        words = connection.execute(
            "SELECT * FROM words ORDER BY created_at DESC, id DESC"
        ).fetchall()
    return render_template("index.html", words=words, word=word)


@app.route("/delete/<int:word_id>", methods=["GET", "POST"])
def delete_word(word_id):
    with get_connection() as connection:
        connection.execute("DELETE FROM words WHERE id = ?", (word_id,))
    return redirect(url_for("home"))


@app.route("/api/ai/word-assist", methods=["POST"])
def ai_word_assist():
    payload = request.get_json(silent=True) or {}
    raw_word = payload.get("word") if isinstance(payload, dict) else ""
    if not raw_word:
        raw_word = request.form.get("english_word") or request.form.get("word") or ""
    word = str(raw_word).strip()

    if not word:
        return jsonify({"error": "Вкажіть англійське слово."}), 400

    try:
        suggestion = generate_word_card(word)
        return jsonify(suggestion), 200
    except AiServiceError as exc:
        return jsonify({"error": str(exc)}), 503


if __name__ == "__main__":
    app.run(debug=True)