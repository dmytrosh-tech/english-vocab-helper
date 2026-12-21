| # | File and line | Problem | Category | Fix |
|---|---|---|---|---|
| 1 | `src/app.py` (`add_word`) | Duplicate English words are allowed (no case-insensitive check) | Logic / Requirement | Check `LOWER(english_word) = LOWER(?)` and return `400` with error message if a duplicate exists |
| 2 | `src/app.py` (`edit_word`) | Editing a word can create a case-insensitive duplicate | Logic / Requirement | Check for existing words with the same lowercase value (excluding the current `id`) and return `400` |
| 3 | `src/app.py` (`home`, `add_word`, `edit_word`) | Words are not sorted alphabetically ignoring case | Logic / Requirement | Sort query results with `ORDER BY english_word COLLATE NOCASE ASC` |
| 4 | `src/app.py` (`edit_word`) | Word list disappears on edit validation error | Bug / UX | Pass `get_all_words()` instead of an empty list when re-rendering `index.html` |
| 5 | `src/app.py` (`delete_word`) | Deletion route allows `GET` and ignores missing records | Security / Reliability | Restrict `/delete/<int:word_id>` to `POST` and return `404` if `cursor.rowcount == 0` |
| 6 | `src/app.py` (`__main__`) | Flask `debug=True` is hardcoded | Security | Control debug mode via `FLASK_DEBUG` environment variable |
| 7 | `src/app.py` (`home`, `add_word`, `edit_word`) | Duplicated SQL query for fetching all words | Refactoring | Extract shared query into `get_all_words()` |
| 8 | `src/templates/index.html` | No delete confirmation and form inputs clear on validation error | UX | Add `onsubmit="return confirm('Delete this word?');"` and preserve values via `form_data` |