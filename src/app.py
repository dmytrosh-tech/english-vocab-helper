import sqlite3
from pathlib import Path

from flask import Flask


app = Flask(__name__)

DATABASE_PATH = Path(__file__).resolve().parent / "wordmate.db"


def init_db():
    with sqlite3.connect(DATABASE_PATH) as connection:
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


init_db()


@app.route("/")
def home():
    return "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>WordMate</title></head><body><h1>WordMate</h1></body></html>"


if __name__ == "__main__":
    app.run(debug=True)
