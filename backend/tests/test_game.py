import pytest

from game import GameStatus, LetterState, max_guesses_for, score_guess, status_after

C, P, A = LetterState.CORRECT, LetterState.PRESENT, LetterState.ABSENT


@pytest.mark.parametrize(
    "guess, answer, expected",
    [
        ("crane", "crane", [C, C, C, C, C]),
        ("ghost", "crane", [A, A, A, A, A]),
        ("react", "crane", [P, P, C, P, A]),
        # Duplicate letters in the guess, one copy in the answer: only one gets credit.
        ("speed", "abide", [A, A, P, A, P]),
        ("eerie", "crane", [A, A, P, A, C]),  # green on the last E, other E's gray
        ("allee", "eagle", [P, P, A, P, C]),  # one L in answer: first L yellow, second gray
        # Duplicate letters in the answer: both copies can light up.
        ("level", "lever", [C, C, C, C, A]),
        ("lolly", "hello", [A, P, C, C, A]),  # both answer L's are used by greens
        # Three T's vs two in the answer: one green, one yellow, one gray.
        ("tatty", "treat", [C, P, P, A, A]),
    ],
)
def test_score_guess(guess, answer, expected):
    assert score_guess(guess, answer) == expected


def test_score_guess_is_case_insensitive():
    assert score_guess("CRANE", "crane") == [C] * 5


def test_score_guess_rejects_length_mismatch():
    with pytest.raises(ValueError):
        score_guess("cranes", "crane")


@pytest.mark.parametrize("n", [5, 6, 7, 8])
def test_max_guesses_is_length_plus_one(n):
    assert max_guesses_for(n) == n + 1


def test_status_after():
    assert status_after([], "crane", 6) is GameStatus.IN_PROGRESS
    assert status_after(["ghost"], "crane", 6) is GameStatus.IN_PROGRESS
    assert status_after(["ghost", "crane"], "crane", 6) is GameStatus.WON
    assert status_after(["ghost"] * 6, "crane", 6) is GameStatus.LOST
    # Winning on the very last turn is a win, not a loss.
    assert status_after(["ghost"] * 5 + ["crane"], "crane", 6) is GameStatus.WON
