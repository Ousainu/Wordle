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
- Type with the physical keyboard or the on-screen keyboard. The on-screen keys take the best color each letter has earned so far.
- Every guess is scored green/yellow/gray with Wordle's repeated-letter rules, and the board keeps the whole guess history.
- Guesses that are too short, or not real words, shake the row and do not use up a turn.
- A win or loss shows a result card, and a loss reveals the answer.
- Play any number of games. The sidebar lists them all (status, progress, answer once finished), and you can jump back into any of them. A reload resumes the last game you viewed.
- Works on phones: tiles resize to fit both the width and the height of the screen.

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/games` | Create a game. Body: `{"word_length": 5..8}` (default 5). Returns `201` with the game state. |
| `GET` | `/games` | List games, most recently played first (`?limit=1..100`). |
| `GET` | `/games/{id}` | Get a game's state. |
| `POST` | `/games/{id}/guesses` | Submit a guess. Body: `{"guess": "crane"}`. Returns the updated state. |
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
  "answer": null,
  "created_at": "…",
  "updated_at": "…"
}
```

`status` is `in_progress`, `won` or `lost`. `feedback` uses `correct` (green), `present` (yellow) and `absent` (gray). `answer` stays `null` until the game is over, so it never reaches the client while you're still playing.

Errors come back as `{"detail": "...", "code": "..."}`:

| Status | `code` | When |
| --- | --- | --- |
| 404 | `not_found` | No game with that id |
| 409 | `game_over` | The game is already won or lost |
| 422 | `wrong_length` | Guess length ≠ the game's word length |
| 422 | `not_a_word` | Guess is not in the dictionary |

Bad request bodies (word length outside 5–8, non-letter guesses) get FastAPI's standard 422 validation response. A rejected guess never uses up a turn.

## Design notes

**Backend layout** (`backend/`)

- `game.py`: pure game rules, with no I/O. `score_guess` runs two passes. The first marks greens and counts the answer letters left over. The second hands out yellows left to right, only while unused copies of the letter remain. This is what makes repeated letters score correctly (for example, `SPEED` against `ABIDE` gives exactly one yellow E).
- `words.py`: loads the word lists once and caches them.
- `store.py`: SQLite persistence. There are two tables, `games` and `guesses`, and each guess stores its feedback, so scoring runs only once per guess.
- `main.py`: the FastAPI routes, schemas and error handling.

**Storage.** SQLite ships with Python and needs no setup. Games survive restarts and hot reloads, and the file sits at `backend/data/wordle.db` (override it with `WORDLE_DB_PATH`). Each guess runs in a `BEGIN IMMEDIATE` transaction, so two requests that race on the same game can't both take the last turn. Moving to Postgres would only mean replacing `store.py`.

**Word lists** (`backend/words/`)

- `valid_N.txt`: every word accepted as a guess, about 109k in total. These are the 5–8 letter words from the MIT-licensed [`word-list`](https://github.com/sindresorhus/word-list) package.
- `answers_N.txt`: the words a game can pick as its answer, about 2,000 in total. They are curated to be common and never plural, and a test checks that every answer is also a valid guess.

Keeping the two lists separate is the same approach Wordle takes: guesses accept obscure words, but answers are always words people know.

**Frontend layout** (`frontend/src/`)

- `App.jsx`: game flow and input handling.
- `api.js`: a small fetch wrapper. The API base URL can be overridden with `VITE_API_URL`.
- `components/`: `Board`, `Keyboard`, `NewGame` and `GameList`.

Key presses read the current guess from refs rather than from render state. Without that, quick typing ending in Enter could submit a stale, one-letter-short guess.

---

## Original assignment

### Background

Wordle is a simple game in which you have to guess a five-letter word. You get six guesses, learning a little more information with each guess, and eventually narrow your guesses down to find the answer.

You can play an online version of Wordle [here](https://www.nytimes.com/games/wordle/index.html).

### Rules

1. Letters that are in the answer and in the right place turn green.
2. Letters that are in the answer but in the wrong place turn yellow.
3. Letters that are not in the answer turn gray.
4. Answers are never plural.
5. Letters can appear more than once. So if your guess includes two of one letter, they may both turn yellow, both turn green, or one could be yellow and the other green.
6. Each guess must be a valid word in Wordle's dictionary. You can't guess ABCDE, for instance.
7. You do not have to include correct letters in subsequent guesses.
8. You have six guesses to solve the Wordle.

### Goal

Your goal is to design and build a full stack Wordle application with both a REST API backend and a React frontend.

In our version of Wordle, there are 2 key differences from the original:

1. **Multiple Games**: The user can create and play as many games as they want.
2. **Configurable Word Length**: The user can configure the number of letters in the target word to be anywhere between 5 to 8 letters, but they will always only have N+1 turns to guess the word. For instance, traditional Wordle involves guessing a five-letter word over six turns, but in our version, the user can pick 7 as the number of letters and get 8 turns to guess the word.

### Backend Requirements

- Build a REST API that supports:
  - Creating a new game (with configurable word length 5-8)
  - Submitting guesses and receiving feedback (green/yellow/gray for each letter)
  - Retrieving game state
  - Validating that guesses are real words
- Use appropriate data storage for game state

### Frontend Requirements

- Build a React UI that allows users to:
  - Start a new game with a selected word length (5-8 letters)
  - Enter guesses via an on-screen keyboard or physical keyboard
  - See feedback for each guess (green/yellow/gray letters)
  - View their guess history for the current game
  - See when they've won or lost

**Use of AI is allowed and encouraged for this assessment.**

