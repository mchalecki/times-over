from fastapi.testclient import TestClient

from conftest import auth_headers


def _setup_two_entry_game(client: TestClient, rounds: int = 2) -> tuple[str, dict, dict]:
    host = client.post(
        "/api/rooms",
        json={
            "displayName": "Ania",
            "settings": {
                "numberOfTeams": 2,
                "numberOfRounds": rounds,
                "secondsPerTry": 30,
                "secondsSubtractedForSkip": 0,
                "duplicatePolicy": "dont_allow",
                "suggestedEntriesPerPlayer": 2,
            },
        },
    ).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Tomek"}).json()

    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Kawa"},
    )
    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Herbata"},
    )
    started = client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(host["playerToken"]),
        json={
            "teams": [
                {"name": "Czerwoni", "playerIds": [host["playerId"]]},
                {"name": "Niebiescy", "playerIds": [p2["playerId"]]},
            ]
        },
    )
    assert started.status_code == 200
    return code, host, p2


def test_human_in_the_loop_turn_corrections_and_reopen(client: TestClient) -> None:
    code, host, p2 = _setup_two_entry_game(client, rounds=2)

    # Turn 1: Host starts, guesses 1st word, skips 2nd word -> deck empty -> SUMMARY
    t1 = client.post(
        f"/api/rooms/{code}/turns/start", headers=auth_headers(host["playerToken"])
    ).json()
    turn1_id = t1["activeTurn"]["id"]
    assert t1["activeTurn"]["currentEntry"] is not None

    after_guess = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/action",
        headers=auth_headers(host["playerToken"]),
        json={"action": "GUESS"},
    ).json()
    assert after_guess["activeTurn"]["status"] == "ACTIVE"

    after_skip = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/action",
        headers=auth_headers(host["playerToken"]),
        json={"action": "SKIP"},
    ).json()
    assert after_skip["activeTurn"]["status"] == "SUMMARY"
    events = after_skip["activeTurn"]["events"]
    assert len(events) == 2
    assert events[0]["guessed"] is True
    assert events[1]["guessed"] is False

    # Close turn 1 -> 1 entry remains in round, activeTeamIndex moves to 1 (Niebiescy)
    closed = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/close",
        headers=auth_headers(host["playerToken"]),
    ).json()
    assert closed["phase"] == "PLAYING"
    assert closed["activeTurn"] is None
    assert closed["activeTeamIndex"] == 1
    assert closed["remainingEntriesInRound"] == 1
    assert closed["scores"][0] == [1, 0]
    assert closed["canReviewPreviousTurn"] is True

    # Human-in-the-loop: Reopen previous turn from WAITING_FOR_READY and flip skipped -> GUESSED
    reopened = client.post(
        f"/api/rooms/{code}/turns/reopen-previous",
        headers=auth_headers(host["playerToken"]),
    ).json()
    assert reopened["activeTurn"]["id"] == turn1_id
    assert reopened["activeTurn"]["status"] == "SUMMARY"
    assert reopened["activeTeamIndex"] == 0

    skipped_ev_id = reopened["activeTurn"]["events"][1]["eventId"]
    toggled = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/events/{skipped_ev_id}/toggle",
        headers=auth_headers(host["playerToken"]),
        json={},
    ).json()
    assert toggled["activeTurn"]["events"][1]["guessed"] is True
    assert toggled["activeTurn"]["events"][1]["wasCorrected"] is True
    assert toggled["scores"][0] == [2, 0]
    assert toggled["remainingEntriesInRound"] == 0

    # Closing summary now detects 0 remaining entries -> enters ROUND_SUMMARY!
    round_end = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/close",
        headers=auth_headers(host["playerToken"]),
    ).json()
    assert round_end["phase"] == "ROUND_SUMMARY"
    assert round_end["scores"][0] == [2, 0]
    assert round_end["canReviewPreviousTurn"] is True

    # Human-in-the-loop from ROUND_SUMMARY: actually the 2nd word was NOT guessed!
    reopened_from_board = client.post(
        f"/api/rooms/{code}/turns/reopen-previous",
        headers=auth_headers(host["playerToken"]),
    ).json()
    assert reopened_from_board["phase"] == "PLAYING"
    assert reopened_from_board["activeTurn"]["id"] == turn1_id

    toggled_back = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/events/{skipped_ev_id}/toggle",
        headers=auth_headers(host["playerToken"]),
        json={"guessed": False},
    ).json()
    assert toggled_back["remainingEntriesInRound"] == 1
    assert toggled_back["scores"][0] == [1, 0]

    closed_again = client.post(
        f"/api/rooms/{code}/turns/{turn1_id}/close",
        headers=auth_headers(host["playerToken"]),
    ).json()
    assert closed_again["phase"] == "PLAYING"
    assert closed_again["activeTeamIndex"] == 1
    assert closed_again["remainingEntriesInRound"] == 1

    # Player 2 claims Turn 2 on their own phone (hybrid mode!) and guesses the remaining entry
    t2 = client.post(
        f"/api/rooms/{code}/turns/start", headers=auth_headers(p2["playerToken"])
    ).json()
    turn2_id = t2["activeTurn"]["id"]
    assert t2["activeTurn"]["presenterName"] == "Tomek"
    assert t2["activeTurn"]["teamName"] == "Niebiescy"

    t2_done = client.post(
        f"/api/rooms/{code}/turns/{turn2_id}/action",
        headers=auth_headers(p2["playerToken"]),
        json={"action": "GUESS"},
    ).json()
    assert t2_done["activeTurn"]["status"] == "SUMMARY"

    r1_summary = client.post(
        f"/api/rooms/{code}/turns/{turn2_id}/close",
        headers=auth_headers(p2["playerToken"]),
    ).json()
    assert r1_summary["phase"] == "ROUND_SUMMARY"
    assert r1_summary["scores"][0] == [1, 1]
    assert r1_summary["totals"] == [1, 1]

    # Host advances to Round 2 -> all entries return to the deck
    r2 = client.post(
        f"/api/rooms/{code}/rounds/next", headers=auth_headers(host["playerToken"])
    ).json()
    assert r2["phase"] == "PLAYING"
    assert r2["currentRound"] == 2
    assert r2["remainingEntriesInRound"] == 2
