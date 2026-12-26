import sqlite3
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, url_for

try:
    from src.ai_service import (
        AiServiceError,
        answer_with_rag,
        delete_embedding,
        generate_word_card,
        upsert_embedding,
    )
    from src.agent_service import run_agent
except ImportError:
    from ai_service import (
        AiServiceError,
        answer_with_rag,
        delete_embedding,
        generate_word_card,
        upsert_embedding,
    )
    from agent_service import run_agent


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


def format_word_for_rag(english_word: str, translation: str, example_sentence: str = "") -> str:
    text = f"Word: {english_word} | Translation: {translation}"
    if example_sentence:
        text += f" | Example: {example_sentence}"
    return text


def sync_upsert_embedding(word_id: int, english_word: str, translation: str, example_sentence: str = "") -> None:
    try:
        content = format_word_for_rag(english_word, translation, example_sentence)
        upsert_embedding(word_id, content)
    except Exception as exc:
        app.logger.warning("RAG upsert skipped for word_id=%s: %s", word_id, exc)


def sync_delete_embedding(word_id: int) -> None:
    try:
        delete_embedding(word_id)
    except Exception as exc:
        app.logger.warning("RAG delete skipped for word_id=%s: %s", word_id, exc)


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
        cursor = connection.execute(
            """
            INSERT INTO words (english_word, translation, example_sentence)
            VALUES (?, ?, ?)
            """,
            (word["english_word"], word["translation"], word["example_sentence"]),
        )
        new_id = cursor.lastrowid

    sync_upsert_embedding(
        new_id,
        word["english_word"],
        word["translation"],
        word["example_sentence"],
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

        sync_upsert_embedding(
            word_id,
            updated_word["english_word"],
            updated_word["translation"],
            updated_word["example_sentence"],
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
    sync_delete_embedding(word_id)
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


@app.route("/ai/reindex", methods=["POST"])
def ai_reindex():
    with get_connection() as connection:
        words = connection.execute(
            "SELECT id, english_word, translation, example_sentence FROM words ORDER BY id ASC"
        ).fetchall()

    indexed = 0
    try:
        for row in words:
            content = format_word_for_rag(
                row["english_word"],
                row["translation"],
                row["example_sentence"] or "",
            )
            upsert_embedding(row["id"], content)
            indexed += 1
    except AiServiceError as exc:
        return jsonify({"error": str(exc), "indexed": indexed}), 503
    except Exception as exc:
        return jsonify({"error": f"Помилка переіндексації: {exc}", "indexed": indexed}), 500

    return jsonify({"status": "ok", "indexed": indexed}), 200


@app.route("/api/ai/rag", methods=["POST"])
def ai_rag_ask():
    payload = request.get_json(silent=True) or {}
    raw_question = payload.get("question") if isinstance(payload, dict) else ""
    if not raw_question:
        raw_question = request.form.get("question") or ""
    question = str(raw_question).strip()

    if not question:
        return jsonify({"error": "Введіть запитання для пошуку по словнику."}), 400

    try:
        result = answer_with_rag(question, top_k=3)
        return jsonify(result), 200
    except AiServiceError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:
        return jsonify({"error": f"Помилка RAG-пошуку: {exc}"}), 500


@app.route("/api/ai/agent", methods=["POST"])
def ai_agent_ask():
    payload = request.get_json(silent=True) or {}
    raw_message = payload.get("message") if isinstance(payload, dict) else ""
    if not raw_message:
        raw_message = request.form.get("message") or ""
    message = str(raw_message).strip()

    if not message:
        return jsonify({"error": "Поле 'message' обов'язкове."}), 400

    try:
        result = run_agent(message)
        return jsonify(result), 200
    except AiServiceError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:
        return jsonify({"error": f"Помилка AI-агента: {exc}"}), 500


if __name__ == "__main__":
    app.run(debug=True)