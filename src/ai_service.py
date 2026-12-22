import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

try:
    import psycopg
    from pgvector.psycopg import register_vector
except ImportError:
    psycopg = None
    register_vector = None

try:
    import pg8000.dbapi
except ImportError:
    pg8000 = None

DEFAULT_ENDPOINT = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:4b"
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "ai1-system.txt"

DEFAULT_RAG_DB_URL = "postgresql://postgres:postgres@localhost:5433/postgres"
DEFAULT_EMBED_MODEL = "embeddinggemma"
EMBED_DIM = 768
RAG_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "ai2-system.txt"

RESPONSE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "translation": {"type": "string", "description": "Ukrainian translation of the word"},
        "partOfSpeech": {"type": "string", "description": "Part of speech (noun, verb, adjective, etc.)"},
        "example": {"type": "string", "description": "Short example sentence containing the word"},
    },
    "required": ["translation", "partOfSpeech", "example"],
    "additionalProperties": False,
}


class AiServiceError(Exception):
    """User-safe error returned when AI-1 is unavailable or invalid."""


def load_system_prompt(path: Path = PROMPT_PATH) -> str:
    return path.read_text(encoding="utf-8").strip()


def generate_word_card(word: str) -> dict[str, str]:
    cleaned_word = (word or "").strip()
    if not cleaned_word:
        raise AiServiceError("Введіть англійське слово для генерації картки.")

    endpoint = os.getenv("OLLAMA_ENDPOINT", DEFAULT_ENDPOINT).rstrip("/")
    model = os.getenv("OLLAMA_MODEL", DEFAULT_MODEL)
    timeout_sec = int(os.getenv("OLLAMA_TIMEOUT", "180"))

    payload = {
        "model": model,
        "stream": False,
        "format": RESPONSE_SCHEMA,
        "options": {"temperature": 0.2},
        "messages": [
            {"role": "system", "content": load_system_prompt()},
            {"role": "user", "content": f"English word: {cleaned_word}"},
        ],
    }

    req = urllib.request.Request(
        url=f"{endpoint}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            raw_body = resp.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AiServiceError("AI-функція тимчасово недоступна, спробуйте пізніше.")

    try:
        outer = json.loads(raw_body)
        content = outer.get("message", {}).get("content", "")
        data = json.loads(content) if isinstance(content, str) else content
    except (ValueError, TypeError, AttributeError):
        raise AiServiceError("Модель повернула некоректний формат відповіді. Спробуйте ще раз.")

    translation = str(data.get("translation", "")).strip() if isinstance(data, dict) else ""
    part_of_speech = str(data.get("partOfSpeech", "")).strip() if isinstance(data, dict) else ""
    example = str(data.get("example", "")).strip() if isinstance(data, dict) else ""

    if not translation or not part_of_speech or not example:
        raise AiServiceError("Модель повернула неповні дані. Перевірте слово або заповніть поля вручну.")

    return {
        "translation": translation,
        "partOfSpeech": part_of_speech,
        "example": example,
    }


def _rag_db_url() -> str:
    return os.getenv("RAG_DATABASE_URL", DEFAULT_RAG_DB_URL)


def _ollama_endpoint() -> str:
    return os.getenv("OLLAMA_ENDPOINT", DEFAULT_ENDPOINT).rstrip("/")


def get_embedding(text: str) -> list[float]:
    cleaned = (text or "").strip()
    if not cleaned:
        raise AiServiceError("Порожній текст для генерації ембедингу.")

    model = os.getenv("OLLAMA_EMBED_MODEL", DEFAULT_EMBED_MODEL)
    timeout_sec = int(os.getenv("OLLAMA_TIMEOUT", "180"))

    payload = {"model": model, "input": cleaned}
    req = urllib.request.Request(
        url=f"{_ollama_endpoint()}/api/embed",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise AiServiceError("Сервіс ембедингів Ollama недоступний. Перевірте, чи запущена Ollama.")

    embeddings = data.get("embeddings")
    if not isinstance(embeddings, list) or not embeddings or not isinstance(embeddings[0], list):
        raise AiServiceError("Ollama повернула некоректний формат ембедингу.")

    vector = [float(x) for x in embeddings[0]]
    if len(vector) != EMBED_DIM:
        raise AiServiceError(f"Очікувався вектор розмірності {EMBED_DIM}, отримано {len(vector)}.")

    return vector


def _vector_literal(vector: list[float]) -> str:
    return json.dumps(vector)


def _connect_rag_db():
    url = _rag_db_url()
    if psycopg is not None and register_vector is not None:
        conn = psycopg.connect(url)
        register_vector(conn)
        return conn

    if pg8000 is not None:
        parsed = urllib.parse.urlparse(url)
        password = urllib.parse.unquote(parsed.password) if parsed.password is not None else None
        return pg8000.dbapi.connect(
            user=urllib.parse.unquote(parsed.username or "postgres"),
            password=password,
            host=parsed.hostname or "localhost",
            port=parsed.port or 5432,
            database=(parsed.path or "/postgres").lstrip("/") or "postgres",
        )

    raise AiServiceError(
        "Немає доступного драйвера PostgreSQL. Встановіть pg8000: py -m pip install pg8000"
    )


def upsert_embedding(record_id: int, content: str) -> None:
    vec_str = _vector_literal(get_embedding(content))
    sql = """
        INSERT INTO record_embeddings (record_id, content, embedding)
        VALUES (%s, %s, %s::vector)
        ON CONFLICT (record_id)
        DO UPDATE SET content = EXCLUDED.content, embedding = EXCLUDED.embedding
    """
    conn = _connect_rag_db()
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql, (record_id, content, vec_str))
        finally:
            cur.close()
        conn.commit()
    finally:
        conn.close()


def delete_embedding(record_id: int) -> None:
    conn = _connect_rag_db()
    try:
        cur = conn.cursor()
        try:
            cur.execute("DELETE FROM record_embeddings WHERE record_id = %s", (record_id,))
        finally:
            cur.close()
        conn.commit()
    finally:
        conn.close()


def search_similar(query: str, top_k: int = 3) -> list[dict[str, Any]]:
    vec_str = _vector_literal(get_embedding(query))
    sql = """
        SELECT record_id, content, (embedding <=> %s::vector) AS distance
        FROM record_embeddings
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """
    conn = _connect_rag_db()
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql, (vec_str, vec_str, top_k))
            rows = cur.fetchall()
        finally:
            cur.close()
    finally:
        conn.close()

    return [
        {
            "record_id": row[0],
            "content": row[1],
            "distance": float(row[2]),
        }
        for row in rows
    ]


def answer_with_rag(question: str, top_k: int = 3) -> dict[str, Any]:
    cleaned_q = (question or "").strip()
    if not cleaned_q:
        raise AiServiceError("Введіть запитання для пошуку по словнику.")

    sources = search_similar(cleaned_q, top_k=top_k)
    if not sources:
        return {
            "answer": "У наданому контексті немає відповіді на це запитання.",
            "sources": [],
        }

    context_blocks = "\n".join(
        f"[{i + 1}] (record_id={s['record_id']}, distance={s['distance']:.4f}) {s['content']}"
        for i, s in enumerate(sources)
    )

    system_prompt = load_system_prompt(RAG_PROMPT_PATH)
    model = os.getenv("OLLAMA_MODEL", DEFAULT_MODEL)
    timeout_sec = int(os.getenv("OLLAMA_TIMEOUT", "180"))

    payload = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"CONTEXT:\n{context_blocks}\n\nQUESTION:\n{cleaned_q}"},
        ],
    }

    req = urllib.request.Request(
        url=f"{_ollama_endpoint()}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            outer = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        raise AiServiceError("Модель генерації відповідей тимчасово недоступна.")

    answer = str(outer.get("message", {}).get("content", "")).strip()
    return {"answer": answer, "sources": sources}