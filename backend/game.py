"""Pure game logic: scoring a guess and deciding the game status. No I/O."""

from collections import Counter
from enum import Enum


class LetterState(str, Enum):
    CORRECT = "correct"  # green: right letter, right spot
    PRESENT = "present"  # yellow: in the word, wrong spot
    ABSENT = "absent"    # gray: not in the word (or all copies already used)


class GameStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    WON = "won"
    LOST = "lost"


def max_guesses_for(word_length: int) -> int:
    """Players always get N+1 turns for an N-letter word."""
    return word_length + 1


def score_guess(guess: str, answer: str) -> list[LetterState]:
    """Score a guess the way Wordle does, handling repeated letters.

    Pass 1 marks exact matches green and counts the answer letters left over.
    Pass 2 walks left to right and marks a letter yellow only while an unused
    copy of it remains, so a guess never gets more yellow/green tiles for a
    letter than the answer contains.
    """
    guess, answer = guess.lower(), answer.lower()
    if len(guess) != len(answer):
        raise ValueError("guess and answer must be the same length")

    result = [LetterState.ABSENT] * len(guess)
    remaining = Counter()

    for i, (g, a) in enumerate(zip(guess, answer)):
        if g == a:
            result[i] = LetterState.CORRECT
        else:
            remaining[a] += 1

    for i, g in enumerate(guess):
        if result[i] is LetterState.CORRECT:
            continue
        if remaining[g] > 0:
            result[i] = LetterState.PRESENT
            remaining[g] -= 1

    return result


def status_after(guesses: list[str], answer: str, max_guesses: int) -> GameStatus:
    if guesses and guesses[-1].lower() == answer.lower():
        return GameStatus.WON
    if len(guesses) >= max_guesses:
        return GameStatus.LOST
    return GameStatus.IN_PROGRESS
