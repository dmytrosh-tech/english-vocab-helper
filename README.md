# WordMate — Словник для вивчення англійської мови

Вебзастосунок для вивчення англійської лексики (Варіант 15). Дозволяє додавати нові слова, зберігати переклади, приклади речень і тренувати словниковий запас.

## Стек технологій
* **Frontend:** HTML, CSS, JavaScript
* **Backend:** Python (Flask)
* **База даних:** SQLite
* **Додатково:** інтеграція з LLM API

## Структура проєкту
* `docs/backlog.md` — беклог проєкту з user stories
* `docs/architecture.png` — схема архітектури системи
* `src/` — вихідний код застосунку

## Статус проєкту
Етап проєктування: створено базову структуру репозиторію, описано архітектуру та беклог.

## AI-1 Word Assist (Local Ollama)

- Requires Ollama running locally with model `qwen3:4b-instruct` (`ollama pull qwen3:4b-instruct`).
- System prompt: `prompts/ai1-system.txt`.
- Endpoint: `POST /api/ai/word-assist` — accepts `{"word": "..."}`, validates non-empty input (`400`), and returns structured JSON (`translation`, `partOfSpeech`, `example`) or service error (`503`).
- UI: **Заповнити штучним інтелектом** button in the add-word form prefills fields before saving to SQLite.