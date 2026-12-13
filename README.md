# Wordle: Full Stack

A Wordle you can play as many times as you like, with 5 to 8 letter words and N+1 guesses. A FastAPI + SQLite backend sits behind a React (Vite) frontend.

## Running it

**Backend** (port 8000). Use Docker:

```
docker compose up --build
```

or run it directly with Python 3.10+:

```
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows; use `source .venv/bin/activate` on macOS/Linux
pip install -r requirements-dev.txt
uvicorn main:app --reload
```

**Frontend** (port 5173). Needs Node 20.19+ (required by Vite 7):

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Interactive API docs are at http://localhost:8000/docs.

**Tests**

```
cd backend
pytest
```

## Features

- Start a game with a 5, 6, 7 or 8 letter word and get one more guess than the word has letters.
- Pick a **word pack**: Classic (everyday words), Science, Vocabulary, Geography, Pop Culture, or Mixed Bag (a random word from any themed pack).
- Turn on **Hints** (casual mode) when you start a game to unlock hint buttons. You can reveal the first letter, a one-line clue (themed packs) and the category (Mixed Bag). Hints never cost a guess, and the games list shows how many you used. Themed games show the clue on the result card when they end.
- Type with the physical keyboard or the on-screen keyboard. The on-screen keys take the best color each letter has earned so far.
- Every guess is scored green/yellow/gray with Wordle's repeated-letter rules, and the board keeps the whole guess history.
- Guesses that are too short, or not real words, shake the row and do not use up a turn.
- A win or loss shows a result card, and a loss reveals the answer.
- Play any number of games. The sidebar lists them all (status, progress, answer once finished), and you can jump back into any of them. A reload resumes the last game you viewed.
- Works on phones: tiles resize to fit both the width and the height of the screen.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/packs` | Word packs, with word counts per length and the hint types each offers. |
| `POST` | `/games` | Create a game. Body: `{"word_length": 5..8, "pack": "science", "hints_enabled": true}` (defaults: 5, `classic`, `false`). Returns `201` with the game state. |
| `GET` | `/games` | List games, most recently played first (`?limit=1..100`). |
| `GET` | `/games/{id}` | Get a game's state. |
| `POST` | `/games/{id}/guesses` | Submit a guess. Body: `{"guess": "crane"}`. Returns the updated state. |
| `POST` | `/games/{id}/hints` | Reveal a hint. Body: `{"type": "first_letter" \| "category" \| "clue"}`. Returns the updated state; repeating a hint is a no-op. |
| `DELETE` | `/games/{id}` | Delete a game. |
| `GET` | `/words/{word}` | Check whether a word is accepted as a guess. |

Game state:

```json
{
  "id": "6f1c…",
  "word_length": 5,
  "max_guesses": 6,
  "guesses_remaining": 5,
  "status": "in_progress",
  "guesses": [
    { "word": "react", "feedback": ["present", "present", "correct", "present", "absent"] }
  ],
  "pack": { "id": "mixed", "name": "Mixed Bag" },
  "hints_enabled": true,
  "available_hints": ["first_letter", "category", "clue"],
  "hints": [{ "type": "category", "value": "Science" }],
  "answer": null,
  "clue": null,
  "created_at": "…",
  "updated_at": "…"
}
```

`status` is `in_progress`, `won` or `lost`. `feedback` uses `correct` (green), `present` (yellow) and `absent` (gray). `answer` stays `null` until the game is over, so it never reaches the client while you're still playing. `clue` works the same way. Before the game ends, a clue reaches the client only if you reveal it as a hint.

Errors come back as `{"detail": "...", "code": "..."}`:

| Status | `code` | When |
| --- | --- | --- |
| 404 | `not_found` | No game with that id |
| 409 | `game_over` | The game is already won or lost |
| 422 | `wrong_length` | Guess length ≠ the game's word length |
| 422 | `not_a_word` | Guess is not in the dictionary |
| 422 | `unknown_pack` | No pack with that id |
| 409 | `hints_disabled` | The game was started with hints off |
| 422 | `hint_unavailable` | The game's pack doesn't offer that hint (e.g. a clue in Classic) |

Bad request bodies (word length outside 5–8, non-letter guesses) get FastAPI's standard 422 validation response. A rejected guess never uses up a turn.

## Design notes

**Backend layout** (`backend/`)

- `game.py`: pure game rules, with no I/O. `score_guess` runs two passes. The first marks greens and counts the answer letters left over. The second hands out yellows left to right, only while unused copies of the letter remain. This is what makes repeated letters score correctly (for example, `SPEED` against `ABIDE` gives exactly one yellow E).
- `words.py`: loads the word lists once and caches them.
- `packs.py`: the word-pack registry. Picks a game's answer along with its clue and category.
- `store.py`: SQLite persistence. There are two tables, `games` and `guesses`, and each guess stores its feedback, so scoring runs only once per guess. A game also stores its pack, its hints setting, its answer's clue and category, and the hints revealed so far. Databases created before packs existed get the new columns added automatically on startup.
- `main.py`: the FastAPI routes, schemas and error handling.

**Storage.** SQLite ships with Python and needs no setup. Games survive restarts and hot reloads, and the file sits at `backend/data/wordle.db` (override it with `WORDLE_DB_PATH`). Each guess runs in a `BEGIN IMMEDIATE` transaction, so two requests that race on the same game can't both take the last turn. Moving to Postgres would only mean replacing `store.py`.

**Word lists** (`backend/words/`)

- `valid_N.txt`: every word accepted as a guess, about 109k in total. These are the 5–8 letter words from the MIT-licensed [`word-list`](https://github.com/sindresorhus/word-list) package.
- `answers_N.txt`: the words a game can pick as its answer, about 2,000 in total. They are curated to be common and never plural, and a test checks that every answer is also a valid guess.

- `packs/<pack>.txt`: themed answers, one `word: clue` per line, with at least 13 words per length in each pack. Tests check that no clue contains its own word. Pack words are also accepted as guesses, so proper nouns like `kenya` work.

Keeping the guess and answer lists separate is the same approach Wordle takes: guesses accept obscure words, but answers are always words people know.

**Frontend layout** (`frontend/src/`)

- `App.jsx`: game flow and input handling.
- `api.js`: a small fetch wrapper. The API base URL can be overridden with `VITE_API_URL`.
- `components/`: `Board`, `Keyboard`, `NewGame` (pack, length and hints switch), `HintPanel`, `GameList` and `ThemeToggle`.
- The new-game choices are remembered between visits.

Key presses read the current guess from refs rather than from render state. Without that, quick typing ending in Enter could submit a stale, one-letter-short guess.

