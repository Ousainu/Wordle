import pytest
from fastapi.testclient import TestClient

import main
import words
from store import GameStore


@pytest.fixture
def client(tmp_path, monkeypatch):
    store = GameStore(tmp_path / "test.db")
    main.app.dependency_overrides[main.get_store] = lambda: store
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def new_game(client, length=5, answer=None, monkeypatch=None):
    if answer is not None:
        monkeypatch.setattr(words, "random_answer", lambda n: answer)
    res = client.post("/games", json={"word_length": length})
    assert res.status_code == 201, res.text
    return res.json()


@pytest.mark.parametrize("length", [5, 6, 7, 8])
def test_create_game(client, length):
    game = new_game(client, length)
    assert game["word_length"] == length
    assert game["max_guesses"] == length + 1
    assert game["guesses_remaining"] == length + 1
    assert game["status"] == "in_progress"
    assert game["guesses"] == []
    assert game["answer"] is None  # never leaked while playing


def test_create_game_defaults_to_five(client):
    res = client.post("/games")
    assert res.status_code == 201
    assert res.json()["word_length"] == 5


@pytest.mark.parametrize("length", [4, 9, 0])
def test_create_game_rejects_bad_length(client, length):
    assert client.post("/games", json={"word_length": length}).status_code == 422


def test_get_game_and_404(client):
    game = new_game(client)
    assert client.get(f"/games/{game['id']}").json()["id"] == game["id"]
    res = client.get("/games/nope")
    assert res.status_code == 404
    assert res.json() == {"detail": "Game not found", "code": "not_found"}


def test_guess_feedback_and_win(client, monkeypatch):
    game = new_game(client, answer="crane", monkeypatch=monkeypatch)
    url = f"/games/{game['id']}/guesses"

    res = client.post(url, json={"guess": "REACT"})
    assert res.status_code == 200
    state = res.json()
    assert state["guesses"] == [
        {"word": "react", "feedback": ["present", "present", "correct", "present", "absent"]}
    ]
    assert state["guesses_remaining"] == 5
    assert state["status"] == "in_progress"
    assert state["answer"] is None

    state = client.post(url, json={"guess": "crane"}).json()
    assert state["status"] == "won"
    assert state["answer"] == "crane"
    assert len(state["guesses"]) == 2

    # Persisted, and no more guesses accepted.
    assert client.get(f"/games/{game['id']}").json()["status"] == "won"
    res = client.post(url, json={"guess": "ghost"})
    assert res.status_code == 409
    assert res.json()["code"] == "game_over"


def test_loss_after_n_plus_one_guesses(client, monkeypatch):
    game = new_game(client, length=5, answer="crane", monkeypatch=monkeypatch)
    url = f"/games/{game['id']}/guesses"
    for i in range(6):
        state = client.post(url, json={"guess": "ghost"}).json()
        assert state["status"] == ("lost" if i == 5 else "in_progress")
    assert state["answer"] == "crane"
    assert state["guesses_remaining"] == 0
    assert client.post(url, json={"guess": "ghost"}).status_code == 409


@pytest.mark.parametrize(
    "guess, code",
    [("abcde", "not_a_word"), ("cran", "wrong_length"), ("cranes", "wrong_length")],
)
def test_invalid_guess_does_not_use_a_turn(client, guess, code):
    game = new_game(client)
    res = client.post(f"/games/{game['id']}/guesses", json={"guess": guess})
    assert res.status_code == 422
    assert res.json()["code"] == code
    assert client.get(f"/games/{game['id']}").json()["guesses_remaining"] == 6


@pytest.mark.parametrize("guess", ["cr4ne", "cr ne", "crané", ""])
def test_non_letter_guess_rejected(client, guess):
    game = new_game(client)
    assert client.post(f"/games/{game['id']}/guesses", json={"guess": guess}).status_code == 422


def test_list_games_multiple(client, monkeypatch):
    first = new_game(client, 5)
    second = new_game(client, 8)
    client.post(f"/games/{first['id']}/guesses", json={"guess": "ghost"})
    listed = client.get("/games").json()
    assert [g["id"] for g in listed] == [first["id"], second["id"]]  # most recently played first
    assert listed[0]["guess_count"] == 1
    assert listed[1]["word_length"] == 8
    assert all(g["answer"] is None for g in listed)


def test_delete_game(client):
    game = new_game(client)
    assert client.delete(f"/games/{game['id']}").status_code == 204
    assert client.get(f"/games/{game['id']}").status_code == 404


def test_check_word(client):
    assert client.get("/words/Crane").json() == {"word": "crane", "valid": True}
    assert client.get("/words/abcde").json()["valid"] is False


@pytest.mark.parametrize("n", [5, 6, 7, 8])
def test_word_lists_consistent(n):
    answers = words.answer_words(n)
    assert len(answers) > 300
    assert all(len(w) == n and w.isalpha() for w in answers)
    assert answers <= words.valid_words(n)
