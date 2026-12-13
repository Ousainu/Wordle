"""Word packs: themed sets of answers, each word with a short clue.

Themed packs live in ``words/packs/<id>.txt``, one ``word: clue`` per line.
Two packs are built from others:
  - ``classic`` uses the general answer lists in ``words/answers_N.txt`` (no clues)
  - ``mixed``   picks from every themed pack, so the category is part of the puzzle
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import random

import words

PACKS_DIR = Path(__file__).parent / "words" / "packs"


@dataclass(frozen=True)
class PackInfo:
    id: str
    name: str
    description: str


THEMED = [
    PackInfo("science", "Science", "Atoms, cells, stars and the forces between them"),
    PackInfo("vocabulary", "Vocabulary", "Words worth knowing, from aloof to vigilant"),
    PackInfo("geography", "Geography", "Landforms, waters and countries of the world"),
    PackInfo("pop_culture", "Pop Culture", "Movies, music, TV and life online"),
]
CLASSIC = PackInfo("classic", "Classic", "Everyday words, the original way to play")
MIXED = PackInfo("mixed", "Mixed Bag", "A random themed word: is it science, geography...?")

ALL_PACKS = [CLASSIC, *THEMED, MIXED]
PACKS_BY_ID = {p.id: p for p in ALL_PACKS}


@dataclass(frozen=True)
class Target:
    """A chosen answer plus what the hints can reveal about it."""

    word: str
    clue: str | None = None
    category: str | None = None  # name of the themed pack the word came from


@lru_cache(maxsize=None)
def _themed_words(pack_id: str) -> dict[int, tuple[Target, ...]]:
    category = PACKS_BY_ID[pack_id].name
    by_length: dict[int, list[Target]] = {}
    with (PACKS_DIR / f"{pack_id}.txt").open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            word, clue = (part.strip() for part in line.split(":", 1))
            word = word.lower()
            by_length.setdefault(len(word), []).append(Target(word, clue, category))
    return {n: tuple(ts) for n, ts in by_length.items()}


def targets(pack_id: str, length: int) -> tuple[Target, ...]:
    if pack_id == CLASSIC.id:
        return tuple(Target(w) for w in sorted(words.answer_words(length)))
    if pack_id == MIXED.id:
        return tuple(t for p in THEMED for t in targets(p.id, length))
    return _themed_words(pack_id).get(length, ())


def themed_word_set(length: int) -> frozenset[str]:
    """Every themed answer of this length, so each one is also accepted as a guess."""
    return frozenset(t.word for p in THEMED for t in targets(p.id, length))


def word_counts(pack_id: str) -> dict[int, int]:
    return {n: len(targets(pack_id, n)) for n in range(words.MIN_LENGTH, words.MAX_LENGTH + 1)}


def choose(pack_id: str, length: int, rng: random.Random | None = None) -> Target:
    if pack_id == CLASSIC.id:
        # Goes through words.random_answer so tests can pin the classic answer.
        return Target(words.random_answer(length))
    options = targets(pack_id, length)
    if not options:
        raise LookupError(f"pack {pack_id!r} has no {length}-letter words")
    return (rng or random).choice(options)
