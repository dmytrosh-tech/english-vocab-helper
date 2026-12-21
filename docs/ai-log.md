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