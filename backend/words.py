"""Word lists: the answers a game can pick, and the dictionary of valid guesses.

Files live in ``words/``:
  - ``valid_N.txt``   every accepted N-letter guess (from the MIT-licensed
                      ``word-list`` package by Sindre Sorhus)
  - ``answers_N.txt`` a curated subset of common, non-plural N-letter words
                      that can be chosen as the target word
"""

from functools import lru_cache
from pathlib import Path
import random

MIN_LENGTH = 5
MAX_LENGTH = 8

WORDS_DIR = Path(__file__).parent / "words"


def _load(filename: str) -> frozenset[str]:
    path = WORDS_DIR / filename
    with path.open(encoding="utf-8") as fh:
        return frozenset(line.strip().lower() for line in fh if line.strip())


@lru_cache(maxsize=None)
def valid_words(length: int) -> frozenset[str]:
    # Every possible answer is accepted as a guess, including themed-pack words
    # the dictionary lacks (country names, newer words like "selfie").
    from packs import themed_word_set  # local import: packs imports this module

    return _load(f"valid_{length}.txt") | answer_words(length) | themed_word_set(length)


@lru_cache(maxsize=None)
def answer_words(length: int) -> frozenset[str]:
    return _load(f"answers_{length}.txt")


def is_valid_word(word: str) -> bool:
    word = word.lower()
    return MIN_LENGTH <= len(word) <= MAX_LENGTH and word in valid_words(len(word))


def random_answer(length: int, rng: random.Random | None = None) -> str:
    rng = rng or random
    return rng.choice(sorted(answer_words(length)))
