# WordMate

A lightweight web application for English learners to save vocabulary with Ukrainian translations, example sentences, and AI-assisted word card generation.

![Main screen](docs/screenshots/main.png)

## Features
- **Vocabulary CRUD:** add, view, edit, and delete English words with Ukrainian translations and example sentences stored in SQLite.
- **AI word assist (`Fill with AI`):** calls `POST /api/ai/word-assist` (using `qwen3:4b-instruct` via Ollama and `prompts/ai1-system.txt`) to generate `translation`, `partOfSpeech`, and `example` in structured JSON, with validation (`400`) and error handling (`503`).
- **AI reliability & security:** includes request timeouts (`90s`), retries (`2` attempts for `429`/`5xx`), output length cap (`num_predict: 500`), rate limiting (`10` requests per `60s`, HTTP `429`), structured logging, and prompt-injection protection.

![Fill with AI](docs/screenshots/ai-fill.png)

## Tech stack
Python, Flask, SQLite, Ollama (`qwen3:4b-instruct`), HTML/CSS, JavaScript

## Project structure
- `src/` — application source code
- `prompts/ai1-system.txt` — system prompt for AI-1 word assist
- `docs/` — architecture (`architecture.png`), backlog (`backlog.md`), AI logs (`ai-log.md`), and screenshots

## How to run
1. Make sure [Ollama](https://ollama.com) is installed and running locally at `http://localhost:11434`.
2. Pull the model:
   ```bash
   ollama pull qwen3:4b-instruct
   ```
3. Run the Flask app:
   ```bash
   python src/app.py
   ```
4. Open the local URL printed in the terminal (e.g., `http://127.0.0.1:5000`).

## Tests
Manual verification of the AI hardening features (rate limit `429`, unavailable service `503`, and prompt-injection handling) is documented in `docs/ai-log.md`. If you have automated tests in `tests/`, run:
```bash
pytest
```

## What I learned
- Building a full CRUD web app with Flask and SQLite.
- Integrating a local LLM via Ollama with structured JSON output.
- Hardening AI endpoints with timeouts, retries, rate limiting, structured logging, and basic prompt-injection defenses.

## Author
Dmytro Tech — [GitHub](https://github.com/dmytrosh-tech) — [Portfolio](https://dmytrosh-tech.github.io)



