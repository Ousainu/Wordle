import os
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

import packs
import words
from game import GameStatus, LetterState, max_guesses_for, score_guess, status_after
from store import GameRecord, GameStore

DB_PATH = os.environ.get("WORDLE_DB_PATH", str(Path(__file__).parent / "data" / "wordle.db"))
CORS_ORIGINS = os.environ.get(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
).split(",")

app = FastAPI(
    title="Wordle API",
    description=(
        "Create Wordle games with 5-8 letter words (N+1 guesses) from themed word packs, "
        "submit guesses, reveal optional hints, read game state."
    ),
    version="1.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_store: GameStore | None = None


def get_store() -> GameStore:
    """Created lazily so tests can override it before any database is opened."""
    global _store
    if _store is None:
        _store = GameStore(DB_PATH)
    return _store


HintType = Literal["first_letter", "category", "clue"]


# ---------- Schemas ----------

class CreateGameRequest(BaseModel):
    word_length: int = Field(5, ge=words.MIN_LENGTH, le=words.MAX_LENGTH, description="Letters in the target word (5-8)")
    pack: str = Field(packs.CLASSIC.id, description="Word pack id, from GET /packs")
    hints_enabled: bool = Field(False, description="Casual mode: allow revealing hints during the game")


class GuessRequest(BaseModel):
    guess: str = Field(..., description="The guessed word; case-insensitive")

    @field_validator("guess")
    @classmethod
    def normalize(cls, v: str) -> str:
        v = v.strip().lower()
        if not v.isascii() or not v.isalpha():
            raise ValueError("guess must contain only letters A-Z")
        return v


class HintRequest(BaseModel):
    type: HintType


class Guess(BaseModel):
    word: str
    feedback: list[LetterState]


class Hint(BaseModel):
    type: HintType
    value: str


class PackRef(BaseModel):
    id: str
    name: str


class Pack(PackRef):
    description: str
    word_counts: dict[int, int] = Field(description="Number of possible answers for each word length")
    hint_types: list[HintType] = Field(description="Hints a game from this pack can offer")


class GameState(BaseModel):
    id: str
    word_length: int
    max_guesses: int
    guesses_remaining: int
    status: GameStatus
    guesses: list[Guess]
    pack: PackRef
    hints_enabled: bool
    available_hints: list[HintType] = Field(description="Hints this game offers (empty when hints are off)")
    hints: list[Hint] = Field(description="Hints revealed so far, in order")
    answer: str | None = Field(None, description="Revealed only once the game is over")
    clue: str | None = Field(None, description="The answer's clue, shown once the game is over")
    created_at: str
    updated_at: str


class GameSummary(BaseModel):
    id: str
    word_length: int
    max_guesses: int
    guess_count: int
    status: GameStatus
    pack: PackRef
    hints_used: int
    answer: str | None = None
    created_at: str
    updated_at: str


class ErrorDetail(BaseModel):
    detail: str
    code: Literal[
        "not_found", "game_over", "wrong_length", "not_a_word",
        "unknown_pack", "no_words", "hints_disabled", "hint_unavailable",
    ]


# ---------- Helpers ----------

def _over(game: GameRecord) -> bool:
    return game.status is not GameStatus.IN_PROGRESS


def _pack_ref(pack_id: str) -> PackRef:
    info = packs.PACKS_BY_ID.get(pack_id)
    return PackRef(id=pack_id, name=info.name if info else pack_id)


def _pack_hint_types(pack_id: str) -> list[HintType]:
    """First letter always; a clue for themed words; the category only when it isn't obvious."""
    types: list[HintType] = ["first_letter"]
    if pack_id == packs.MIXED.id:
        types.append("category")
    if pack_id != packs.CLASSIC.id:
        types.append("clue")
    return types


def available_hints(game: GameRecord) -> list[HintType]:
    if not game.hints_enabled:
        return []
    have = {"first_letter": True, "category": bool(game.category), "clue": bool(game.clue)}
    return [t for t in _pack_hint_types(game.pack) if have[t]]


def hint_value(game: GameRecord, hint_type: str) -> str:
    if hint_type == "first_letter":
        return game.answer[0].upper()
    if hint_type == "category":
        return game.category or ""
    return game.clue or ""


def to_state(game: GameRecord) -> GameState:
    return GameState(
        id=game.id,
        word_length=game.word_length,
        max_guesses=game.max_guesses,
        guesses_remaining=game.max_guesses - game.guess_count,
        status=game.status,
        guesses=[Guess(word=g.word, feedback=g.feedback) for g in game.guesses],
        pack=_pack_ref(game.pack),
        hints_enabled=game.hints_enabled,
        available_hints=available_hints(game),
        hints=[Hint(type=t, value=hint_value(game, t)) for t in game.hints],
        answer=game.answer if _over(game) else None,
        clue=game.clue if _over(game) else None,
        created_at=game.created_at,
        updated_at=game.updated_at,
    )


class ApiError(Exception):
    """An expected failure, returned as {"detail": ..., "code": ...}."""

    def __init__(self, status_code: int, code: str, detail: str):
        self.status_code, self.code, self.detail = status_code, code, detail


@app.exception_handler(ApiError)
def handle_api_error(_request: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code})


def _load_live_game(store: GameStore, conn, game_id: str) -> GameRecord:
    game = store.get_game(game_id, conn)
    if game is None:
        raise ApiError(404, "not_found", "Game not found")
    if _over(game):
        raise ApiError(409, "game_over", f"This game is already {game.status.value.replace('_', ' ')}")
    return game


# ---------- Routes ----------

@app.get("/")
def read_root():
    return {"message": "Wordle API", "docs": "/docs"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/packs", response_model=list[Pack])
def list_packs():
    """Word packs to choose from when creating a game."""
    return [
        Pack(
            id=p.id,
            name=p.name,
            description=p.description,
            word_counts=packs.word_counts(p.id),
            hint_types=_pack_hint_types(p.id),
        )
        for p in packs.ALL_PACKS
    ]


@app.post(
    "/games",
    response_model=GameState,
    status_code=status.HTTP_201_CREATED,
    responses={422: {"model": ErrorDetail, "description": "Unknown pack, or no words of that length"}},
)
def create_game(body: CreateGameRequest | None = None, store: GameStore = Depends(get_store)):
    """Start a new game. The answer is hidden until the game ends."""
    body = body or CreateGameRequest()
    if body.pack not in packs.PACKS_BY_ID:
        raise ApiError(422, "unknown_pack", f"Unknown word pack {body.pack!r}")
    try:
        target = packs.choose(body.pack, body.word_length)
    except LookupError:
        raise ApiError(422, "no_words", f"This pack has no {body.word_length}-letter words")

    game = store.create_game(
        body.word_length,
        max_guesses_for(body.word_length),
        target.word,
        pack=body.pack,
        hints_enabled=body.hints_enabled,
        clue=target.clue,
        category=target.category,
    )
    return to_state(game)


@app.get("/games", response_model=list[GameSummary])
def list_games(limit: int = Query(20, ge=1, le=100), store: GameStore = Depends(get_store)):
    """Most recently played games first."""
    return [
        GameSummary(
            id=g.id,
            word_length=g.word_length,
            max_guesses=g.max_guesses,
            guess_count=g.guess_count,
            status=g.status,
            pack=_pack_ref(g.pack),
            hints_used=len(g.hints),
            answer=g.answer if _over(g) else None,
            created_at=g.created_at,
            updated_at=g.updated_at,
        )
        for g in store.list_games(limit)
    ]


@app.get(
    "/games/{game_id}",
    response_model=GameState,
    responses={404: {"model": ErrorDetail}},
)
def get_game(game_id: str, store: GameStore = Depends(get_store)):
    game = store.get_game(game_id)
    if game is None:
        raise ApiError(404, "not_found", "Game not found")
    return to_state(game)


@app.post(
    "/games/{game_id}/guesses",
    response_model=GameState,
    responses={
        404: {"model": ErrorDetail},
        409: {"model": ErrorDetail, "description": "Game is already over"},
        422: {"model": ErrorDetail, "description": "Wrong length or not in the word list"},
    },
)
def submit_guess(game_id: str, body: GuessRequest, store: GameStore = Depends(get_store)):
    """Score a guess. Invalid guesses are rejected and do not use up a turn."""
    with store.transaction() as conn:
        game = _load_live_game(store, conn, game_id)
        if len(body.guess) != game.word_length:
            raise ApiError(422, "wrong_length", f"Guess must be {game.word_length} letters")
        if not words.is_valid_word(body.guess):
            raise ApiError(422, "not_a_word", "Not in word list")

        feedback = score_guess(body.guess, game.answer)
        new_status = status_after(
            [g.word for g in game.guesses] + [body.guess], game.answer, game.max_guesses
        )
        store.add_guess(conn, game, body.guess, feedback, new_status)
        updated = store.get_game(game_id, conn)

    return to_state(updated)


@app.post(
    "/games/{game_id}/hints",
    response_model=GameState,
    responses={
        404: {"model": ErrorDetail},
        409: {"model": ErrorDetail, "description": "Game is over, or was started with hints off"},
        422: {"model": ErrorDetail, "description": "This game doesn't offer that hint"},
    },
)
def reveal_hint(game_id: str, body: HintRequest, store: GameStore = Depends(get_store)):
    """Reveal a hint. Revealing one that is already shown changes nothing."""
    with store.transaction() as conn:
        game = _load_live_game(store, conn, game_id)
        if not game.hints_enabled:
            raise ApiError(409, "hints_disabled", "Hints are off for this game")
        if body.type not in available_hints(game):
            raise ApiError(422, "hint_unavailable", "This game doesn't offer that hint")
        if body.type not in game.hints:
            store.add_hint(conn, game, body.type)
        updated = store.get_game(game_id, conn)

    return to_state(updated)


@app.get("/words/{word}")
def check_word(word: str):
    """Check whether a word is accepted as a guess."""
    return {"word": word.lower(), "valid": words.is_valid_word(word)}


@app.delete("/games/{game_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: {"model": ErrorDetail}})
def delete_game(game_id: str, store: GameStore = Depends(get_store)):
    if not store.delete_game(game_id):
        raise ApiError(404, "not_found", "Game not found")
