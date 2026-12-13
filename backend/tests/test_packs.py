import sqlite3

import pytest
from fastapi.testclient import TestClient

import main
import packs
import words
from store import GameStore

LENGTHS = range(words.MIN_LENGTH, words.MAX_LENGTH + 1)


@pytest.fixture
def client(tmp_path):
    store = GameStore(tmp_path / "test.db")
    main.app.dependency_overrides[main.get_store] = lambda: store
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def pin_target(monkeypatch, target):
    monkeypatch.setattr(packs, "choose", lambda pack_id, length: target)


def create(client, **body):
    res = client.post("/games", json=body)
    assert res.status_code == 201, res.text
    return res.json()


# ---------- Pack data ----------

@pytest.mark.parametrize("pack", [p.id for p in packs.THEMED])
@pytest.mark.parametrize("length", LENGTHS)
def test_themed_pack_has_enough_words(pack, length):
    assert len(packs.targets(pack, length)) >= 10


@pytest.mark.parametrize("pack", [p.id for p in packs.THEMED])
def test_themed_words_are_clean(pack):
    seen = set()
    for length in LENGTHS:
        for t in packs.targets(pack, length):
            assert t.word.isalpha() and t.word.islower() and len(t.word) == length
            assert t.clue and t.word not in t.clue.lower(), f"clue gives away {t.word!r}"
            assert t.category == packs.PACKS_BY_ID[pack].name
            assert t.word not in seen, f"duplicate {t.word!r}"
            seen.add(t.word)


def test_every_pack_answer_is_a_valid_guess():
    for p in packs.ALL_PACKS:
        for length in LENGTHS:
            for t in packs.targets(p.id, length):
                assert words.is_valid_word(t.word), (p.id, t.word)


def test_mixed_pack_draws_from_every_themed_pack():
    categories = {t.category for t in packs.targets("mixed", 5)}
    assert categories == {p.name for p in packs.THEMED}


# ---------- API: packs and creating games ----------

def test_list_packs(client):
    listed = {p["id"]: p for p in client.get("/packs").json()}
    assert list(listed) == ["classic", "science", "vocabulary", "geography", "pop_culture", "mixed"]
    assert listed["classic"]["hint_types"] == ["first_letter"]
    assert listed["science"]["hint_types"] == ["first_letter", "clue"]
    assert listed["mixed"]["hint_types"] == ["first_letter", "category", "clue"]
    assert all(listed["science"]["word_counts"][str(n)] >= 10 for n in LENGTHS)


@pytest.mark.parametrize("pack", ["science", "vocabulary", "geography", "pop_culture", "mixed"])
def test_create_game_from_pack(client, pack):
    game = create(client, word_length=6, pack=pack)
    assert game["pack"]["id"] == pack
    assert game["word_length"] == 6
    assert game["hints_enabled"] is False
    assert game["available_hints"] == []
    assert game["clue"] is None and game["answer"] is None


def test_unknown_pack(client):
    res = client.post("/games", json={"pack": "astrology"})
    assert res.status_code == 422
    assert res.json()["code"] == "unknown_pack"


def test_pack_game_is_playable_and_reveals_clue_at_end(client, monkeypatch):
    pin_target(monkeypatch, packs.Target("comet", "Icy body with a tail", "Science"))
    game = create(client, pack="science")
    state = client.post(f"/games/{game['id']}/guesses", json={"guess": "comet"}).json()
    assert state["status"] == "won"
    assert state["answer"] == "comet"
    assert state["clue"] == "Icy body with a tail"


def test_country_name_accepted_as_guess(client):
    game = create(client, word_length=5, pack="geography")
    res = client.post(f"/games/{game['id']}/guesses", json={"guess": "kenya"})
    assert res.status_code == 200


# ---------- API: hints ----------

def test_hints_disabled_by_default(client):
    game = create(client, pack="science")
    res = client.post(f"/games/{game['id']}/hints", json={"type": "first_letter"})
    assert res.status_code == 409
    assert res.json()["code"] == "hints_disabled"


def test_reveal_hints(client, monkeypatch):
    pin_target(monkeypatch, packs.Target("fjord", "Narrow sea inlet", "Geography"))
    game = create(client, pack="mixed", hints_enabled=True)
    assert game["available_hints"] == ["first_letter", "category", "clue"]
    assert game["hints"] == []
    url = f"/games/{game['id']}/hints"

    state = client.post(url, json={"type": "category"}).json()
    assert state["hints"] == [{"type": "category", "value": "Geography"}]

    state = client.post(url, json={"type": "first_letter"}).json()
    state = client.post(url, json={"type": "clue"}).json()
    assert state["hints"] == [
        {"type": "category", "value": "Geography"},
        {"type": "first_letter", "value": "F"},
        {"type": "clue", "value": "Narrow sea inlet"},
    ]
    assert state["guesses_remaining"] == 6  # hints never cost a guess

    # Asking again is harmless and doesn't duplicate.
    assert len(client.post(url, json={"type": "clue"}).json()["hints"]) == 3
    # Persisted and counted in the game list.
    assert len(client.get(f"/games/{game['id']}").json()["hints"]) == 3
    assert client.get("/games").json()[0]["hints_used"] == 3


@pytest.mark.parametrize(
    "pack, hint",
    [("classic", "clue"), ("classic", "category"), ("science", "category")],
)
def test_unavailable_hints(client, pack, hint):
    game = create(client, pack=pack, hints_enabled=True)
    res = client.post(f"/games/{game['id']}/hints", json={"type": hint})
    assert res.status_code == 422
    assert res.json()["code"] == "hint_unavailable"


def test_classic_first_letter_hint(client, monkeypatch):
    monkeypatch.setattr(words, "random_answer", lambda n: "crane")
    game = create(client, hints_enabled=True)
    assert game["available_hints"] == ["first_letter"]
    state = client.post(f"/games/{game['id']}/hints", json={"type": "first_letter"}).json()
    assert state["hints"] == [{"type": "first_letter", "value": "C"}]


def test_bad_hint_type(client):
    game = create(client, hints_enabled=True)
    assert client.post(f"/games/{game['id']}/hints", json={"type": "answer"}).status_code == 422


def test_no_hints_after_game_over(client, monkeypatch):
    monkeypatch.setattr(words, "random_answer", lambda n: "crane")
    game = create(client, hints_enabled=True)
    client.post(f"/games/{game['id']}/guesses", json={"guess": "crane"})
    res = client.post(f"/games/{game['id']}/hints", json={"type": "first_letter"})
    assert res.status_code == 409
    assert res.json()["code"] == "game_over"


# ---------- Migration ----------

def test_old_database_is_migrated(tmp_path):
    """A database created before packs/hints existed keeps working."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE games (id TEXT PRIMARY KEY, word_length INTEGER NOT NULL, max_guesses INTEGER NOT NULL,
            answer TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
        INSERT INTO games VALUES ('old1', 5, 6, 'crane', 'in_progress', '2026-01-01', '2026-01-01');
        """
    )
    conn.commit()
    conn.close()

    game = GameStore(path).get_game("old1")
    assert game.pack == "classic"
    assert game.hints_enabled is False
    assert game.hints == []
