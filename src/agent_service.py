import datetime
import json
import os
import sqlite3
import urllib.request
from pathlib import Path

try:
    from src.ai_service import search_similar, upsert_embedding
except ImportError:
    from ai_service import search_similar, upsert_embedding

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL_NAME = os.getenv("OLLAMA_MODEL", "qwen3:4b")
DATABASE_PATH = Path(__file__).resolve().parent / "wordmate.db"


def get_today() -> str:
    """Повертає сьогоднішню дату у форматі YYYY-MM-DD."""
    return datetime.date.today().isoformat()


def search_words(query: str, top_k: int = 3) -> list:
    """Шукає схожі слова у векторній базі WordMate."""
    return search_similar(query=query, top_k=int(top_k))


def create_word(english_word: str, translation: str, example_sentence: str = "") -> dict:
    """Додає нове слово у словник SQLite та синхронізує ембединг для RAG."""
    english_word = str(english_word).strip()
    translation = str(translation).strip()
    example_sentence = str(example_sentence or "").strip()

    if not english_word or not translation:
        return {"error": "Потрібно вказати english_word і translation."}

    with sqlite3.connect(DATABASE_PATH) as connection:
        cursor = connection.execute(
            """
            INSERT INTO words (english_word, translation, example_sentence)
            VALUES (?, ?, ?)
            """,
            (english_word, translation, example_sentence),
        )
        new_id = cursor.lastrowid

    content = f"Word: {english_word} | Translation: {translation}"
    if example_sentence:
        content += f" | Example: {example_sentence}"

    rag_synced = True
    try:
        upsert_embedding(new_id, content)
    except Exception:
        rag_synced = False

    return {
        "id": new_id,
        "english_word": english_word,
        "translation": translation,
        "example_sentence": example_sentence,
        "rag_synced": rag_synced,
    }


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_today",
            "description": "Повертає поточну (сьогоднішню) дату.",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_words",
            "description": "Шукає слова та переклади у словнику WordMate за змістом або запитом.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Текст або слово для пошуку.",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "Скільки результатів повернути (за замовчуванням 3).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_word",
            "description": "Додає нове англійське слово з перекладом і прикладом речення у словник WordMate.",
            "parameters": {
                "type": "object",
                "properties": {
                    "english_word": {
                        "type": "string",
                        "description": "Англійське слово або фраза.",
                    },
                    "translation": {
                        "type": "string",
                        "description": "Переклад українською мовою.",
                    },
                    "example_sentence": {
                        "type": "string",
                        "description": "Приклад речення англійською (необов'язково).",
                    },
                },
                "required": ["english_word", "translation"],
            },
        },
    },
]

TOOL_MAP = {
    "get_today": get_today,
    "search_words": search_words,
    "create_word": create_word,
}


def _ollama_chat(messages: list, tools: list | None = None) -> dict:
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "think": False,
        "keep_alive": "15m",
    }
    if tools:
        payload["tools"] = tools

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run_agent(user_message: str, max_steps: int = 5) -> dict:
    messages = [
        {
            "role": "system",
            "content": (
                "Ти помічник WordMate. Якщо користувач питає про дату або "
                "сьогоднішній день — викликай get_today. Якщо користувач шукає "
                "слова в словнику — викликай search_words. Якщо користувач просить "
                "додати нове слово — викликай create_word."
            ),
        },
        {"role": "user", "content": user_message},
    ]
    used_tools = []

    for _ in range(max_steps):
        data = _ollama_chat(messages, tools=TOOLS)
        msg = data.get("message", {})
        messages.append(msg)

        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return {
                "reply": msg.get("content", ""),
                "tools_used": used_tools,
            }

        for call in tool_calls:
            fn = call.get("function", {})
            name = fn.get("name")
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                args = json.loads(args)

            if name in TOOL_MAP:
                try:
                    result = TOOL_MAP[name](**args)
                except Exception as exc:
                    result = f"Помилка інструменту {name}: {exc}"
                used_tools.append({"name": name, "args": args, "result": result})
            else:
                result = f"Невідомий інструмент: {name}"

            messages.append(
                {
                    "role": "tool",
                    "name": name,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    return {
        "reply": "Не вдалося завершити запит за відведену кількість кроків.",
        "tools_used": used_tools,
    }