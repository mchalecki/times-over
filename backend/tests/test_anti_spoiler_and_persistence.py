from fastapi.testclient import TestClient

from conftest import auth_headers
from times_over.config import AppConfig
from times_over.main import create_app


def test_anti_spoiler_and_host_takeover(client: TestClient) -> None:
    host = client.post("/api/rooms", json={"displayName": "Host"}).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Gracz2"}).json()

    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Tajne Hasło"},
    )
    client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(host["playerToken"]),
        json={"teams": [{"name": "A"}, {"name": "B"}]},
    )

    # Player 2 starts the turn on their phone
    started = client.post(
        f"/api/rooms/{code}/turns/start", headers=auth_headers(p2["playerToken"])
    ).json()
    turn_id = started["activeTurn"]["id"]
    assert started["activeTurn"]["currentEntry"]["text"] == "Tajne Hasło"

    # Host (spectating right now) MUST NOT receive the secret word!
    host_view = client.get(
        f"/api/rooms/{code}/state", headers=auth_headers(host["playerToken"])
    ).json()
    assert host_view["activeTurn"]["status"] == "ACTIVE"
    assert host_view["activeTurn"]["currentEntry"] is None
    assert host_view["activeTurn"]["presenterName"] == "Gracz2"

    # Stats endpoint also blocked before game ends (no spoilers!)
    early_stats = client.get(f"/api/rooms/{code}/stats", headers=auth_headers(host["playerToken"]))
    assert early_stats.status_code == 409

    # Host takes over emergency turn -> now host gets the secret word and p2 loses it
    takeover = client.post(
        f"/api/rooms/{code}/turns/{turn_id}/action",
        headers=auth_headers(host["playerToken"]),
        json={"action": "TAKEOVER"},
    ).json()
    assert takeover["activeTurn"]["currentEntry"]["text"] == "Tajne Hasło"

    p2_after = client.get(
        f"/api/rooms/{code}/state", headers=auth_headers(p2["playerToken"])
    ).json()
    assert p2_after["activeTurn"]["currentEntry"] is None


def test_persistence_across_server_restart_and_expired_turn(db_path: str) -> None:
    # Instance 1: create room, start turn, force ends_at into the past, shut down
    app1 = create_app(AppConfig(database_path=db_path))
    with TestClient(app1) as c1:
        host = c1.post("/api/rooms", json={"displayName": "Ania"}).json()
        code = host["roomCode"]
        token = host["playerToken"]

        c1.post(
            f"/api/rooms/{code}/entries",
            headers=auth_headers(token),
            json={"text": "Słońce"},
        )
        c1.post(
            f"/api/rooms/{code}/start",
            headers=auth_headers(token),
            json={"teams": [{"name": "A"}, {"name": "B"}]},
        )
        turn = c1.post(f"/api/rooms/{code}/turns/start", headers=auth_headers(token)).json()[
            "activeTurn"
        ]

        # Simulate timer expiring while server was down
        with app1.state.container.db.transaction() as conn:
            conn.execute("UPDATE turns SET ends_at = started_at - 1000 WHERE id = ?", (turn["id"],))

    # Instance 2: fresh app pointing at the same SQLite DB recovers gracefully!
    app2 = create_app(AppConfig(database_path=db_path))
    with TestClient(app2) as c2:
        state = c2.get(f"/api/rooms/{code}/state", headers=auth_headers(token))
        assert state.status_code == 200
        snap = state.json()
        assert snap["phase"] == "PLAYING"
        assert snap["activeTurn"]["status"] == "SUMMARY"
        assert snap["activeTurn"]["endedReason"] == "TIMEOUT"
        assert snap["activeTurn"]["events"][0]["initialOutcome"] == "TIMEOUT"
        assert snap["activeTurn"]["events"][0]["guessed"] is False


def test_skip_time_penalty_reduces_deadline(client: TestClient) -> None:
    host = client.post(
        "/api/rooms",
        json={
            "displayName": "Host",
            "settings": {
                "numberOfTeams": 2,
                "numberOfRounds": 1,
                "secondsPerTry": 20,
                "secondsSubtractedForSkip": 5,
                "duplicatePolicy": "dont_allow",
                "suggestedEntriesPerPlayer": 2,
            },
        },
    ).json()
    code = host["roomCode"]
    token = host["playerToken"]

    for text in ("Hasło 1", "Hasło 2"):
        client.post(f"/api/rooms/{code}/entries", headers=auth_headers(token), json={"text": text})
    client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(token),
        json={"teams": [{"name": "A"}, {"name": "B"}]},
    )

    started = client.post(f"/api/rooms/{code}/turns/start", headers=auth_headers(token)).json()
    turn_id = started["activeTurn"]["id"]
    initial_ends_at = started["activeTurn"]["endsAt"]

    after_skip = client.post(
        f"/api/rooms/{code}/turns/{turn_id}/action",
        headers=auth_headers(token),
        json={"action": "SKIP"},
    ).json()
    assert after_skip["activeTurn"]["penaltyMs"] == 5000
    assert after_skip["activeTurn"]["endsAt"] == initial_ends_at - 5000
