import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_ENDPOINT = "http://localhost:11434"
DEFAULT_MODEL = "qwen3:4b-instruct"
PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "ai1-system.txt"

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