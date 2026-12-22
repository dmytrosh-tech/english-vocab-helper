# AI-1 Verification Log (WordMate)

- Branch: `feature/ai-1`
- Model: `qwen3:4b-instruct` (Ollama local, `http://localhost:11434/api/chat`)
- Prompt: `prompts/ai1-system.txt`
- Endpoint: `POST /api/ai/word-assist`

## Prompt & Schema Notes
- Structured output schema requires `translation`, `partOfSpeech`, and `example`.
- For `blue`, UI showed `прикметник` on one run and API returned `adjective` on another — worth keeping in mind or tightening Ukrainian wording in `prompts/ai1-system.txt`.

## Verification Summary
- Valid word (`blue`): HTTP 200, JSON with `translation`, `partOfSpeech`, `example`; prefilled in form and verified in UI.
- Empty input (`""`): HTTP 400 Bad Request, JSON error returned without crashing Flask.
- Service unavailable (`503` when Ollama stopped): skipped by decision.


## AI-2 RAG тести (2026-12-22)

- **Моделі:** `qwen3:4b` (генерація), `embeddinggemma` (ембединги, 768-dim)
- **Параметри:** `top_k=3`, `temperature=0.1`
- **Сховище векторів:** PostgreSQL + `pgvector` (резервний драйвер `pg8000` через блокування DLL `psycopg_binary` політикою Windows Application Control)
- **Індекс:** проіндексовано 10 записів (`book`, `apple`, `journey`, `resilient`, `deadline`, `library`, `weather`, `improve`, `reliable`, `schedule`)

| # | Тип запитання | Запитання | Відповідь моделі | Топ-3 джерела (id, слово, distance) | Цитування | Статус |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Пряме | Який переклад слова journey? | подорож [1] | 1: id=1 `journey` (0.3668); 2: id=2 `book` (0.5521); 3: id=7 `weather` (0.5672) | [1] | Пройдено |
| 2 | Пряме | Який приклад речення є для слова deadline? | We must finish the project before the deadline. [1] | 1: id=5 `deadline` (0.2980); 2: id=10 `schedule` (0.5837); 3: id=9 `reliable` (0.5881) | [1] | Пройдено |
| 3 | Пряме | Яке англійське слово означає "надійний"? | reliable [1] | 1: id=9 `reliable` (0.3257); 2: id=4 `resilient` (0.4320); 3: id=5 `deadline` (0.5577) | [1] | Пройдено |
| 4 | Синоніми / перефразування | Яке слово в моєму словнику описує здатність витримувати труднощі й не здаватися? | resilient [1] | 1: id=4 `resilient` (0.3957); 2: id=9 `reliable` (0.5625); 3: id=5 `deadline` (0.6483) | [1] | Пройдено |
| 5 | Без відповіді (OOD) | Який переклад слова submarine? | У наданому контексті немає відповіді на це запитання. | 1: id=9 `reliable` (0.5307); 2: id=6 `library` (0.5744); 3: id=2 `book` (0.5932) | немає (коректна відмова) | Пройдено |

**Висновок:** 5/5 тестів пройдено. Для релевантних запитань (1–4) потрібний запис потрапляє на 1-ше місце з `distance` 0.2980–0.3957 і має коректне цитування `[1]`; для відсутнього слова `submarine` найближчий запис має `distance` 0.5307, і модель чесно повідомляє про відсутність відповіді в контексті.