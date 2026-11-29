from fastapi.testclient import TestClient

from conftest import auth_headers


def test_post_game_statistics_and_hardest_author(client: TestClient) -> None:
    host = client.post(
        "/api/rooms",
        json={
            "displayName": "Ania",
            "settings": {
                "numberOfTeams": 2,
                "numberOfRounds": 1,
                "secondsPerTry": 30,
                "secondsSubtractedForSkip": 0,
                "duplicatePolicy": "dont_allow",
                "suggestedEntriesPerPlayer": 1,
            },
        },
    ).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Bartek"}).json()

    # Ania adds an easy entry; Bartek adds a hard entry
    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Kot"},
    )
    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Konstantynopolitańczykowianeczka"},
    )
    client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(host["playerToken"]),
        json={"teams": [{"name": "Alfa"}, {"name": "Beta"}]},
    )

    # Play turns until the round ends, always skipping Bartek's hard word once before guessing it
    skipped_hard_once = False
    for _ in range(5):
        snap = client.get(
            f"/api/rooms/{code}/state", headers=auth_headers(host["playerToken"])
        ).json()
        if snap["phase"] == "ROUND_SUMMARY":
            break

        started = client.post(
            f"/api/rooms/{code}/turns/start", headers=auth_headers(host["playerToken"])
        ).json()
        turn_id = started["activeTurn"]["id"]

        while True:
            cur = client.get(
                f"/api/rooms/{code}/state", headers=auth_headers(host["playerToken"])
            ).json()
            if cur["activeTurn"]["status"] != "ACTIVE":
                break
            word = cur["activeTurn"]["currentEntry"]["text"]
            if word == "Konstantynopolitańczykowianeczka" and not skipped_hard_once:
                skipped_hard_once = True
                action = "SKIP"
            else:
                action = "GUESS"
            client.post(
                f"/api/rooms/{code}/turns/{turn_id}/action",
                headers=auth_headers(host["playerToken"]),
                json={"action": action},
            )

        client.post(
            f"/api/rooms/{code}/turns/{turn_id}/close",
            headers=auth_headers(host["playerToken"]),
        )

    # Finish the game
    finished = client.post(
        f"/api/rooms/{code}/rounds/next", headers=auth_headers(host["playerToken"])
    ).json()
    assert finished["phase"] == "FINISHED"

    stats_res = client.get(f"/api/rooms/{code}/stats", headers=auth_headers(host["playerToken"]))
    assert stats_res.status_code == 200
    stats = stats_res.json()

    assert stats["totalEntries"] == 2
    assert stats["totalGuesses"] == 2
    assert stats["totalSkips"] == 1
    assert stats["hardestEntries"][0]["text"] == "Konstantynopolitańczykowianeczka"
    assert stats["hardestEntries"][0]["skips"] == 1
    assert stats["hardestEntries"][0]["authorName"] == "Bartek"
    assert stats["authorStats"][0]["displayName"] == "Bartek"
    assert stats["authorStats"][0]["totalSkips"] == 1
    assert stats["authorStats"][0]["avgSkipsPerEntry"] == 1.0
    assert len(stats["roundStats"]) == 1
    assert stats["roundStats"][0]["totalGuesses"] == 2
