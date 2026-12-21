import os
import sqlite3
from pathlib import Path

from flask import Flask, redirect, render_template, request, url_for


app = Flask(__name__)

DATABASE_PATH = Path(__file__).resolve().parent / "wordmate.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def get_all_words():
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM words ORDER BY english_word COLLATE NOCASE ASC"
        ).fetchall()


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
    return render_template("index.html", words=get_all_words())


@app.route("/add", methods=["POST"])
def add_word():
    word, error = validate_word(request.form)
    if error:
        return (
            render_template(
                "index.html",
                words=get_all_words(),
                error=error,
                form_data=request.form,
            ),
            400,
        )

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT id FROM words WHERE LOWER(english_word) = LOWER(?)",
            (word["english_word"],),
        ).fetchone()
        if existing:
            return (
                render_template(
                    "index.html",
                    words=get_all_words(),
                    error="This word already exists.",
                    form_data=request.form,
                ),
                400,
            )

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
            return (
                render_template(
                    "index.html", words=get_all_words(), word=word, error=error
                ),
                400,
            )

        with get_connection() as connection:
            existing = connection.execute(
                "SELECT id FROM words WHERE LOWER(english_word) = LOWER(?) AND id != ?",
                (updated_word["english_word"], word_id),
            ).fetchone()
            if existing:
                return (
                    render_template(
                        "index.html",
                        words=get_all_words(),
                        word=word,
                        error="This word already exists.",
                    ),
                    400,
                )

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

    return render_template("index.html", words=get_all_words(), word=word)


@app.route("/delete/<int:word_id>", methods=["POST"])
def delete_word(word_id):
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM words WHERE id = ?", (word_id,))
        if cursor.rowcount == 0:
            return "Word not found", 404
    return redirect(url_for("home"))


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    app.run(debug=debug_mode)