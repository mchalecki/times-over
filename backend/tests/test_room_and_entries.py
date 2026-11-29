from fastapi.testclient import TestClient

from conftest import auth_headers


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_create_join_and_submit_entries_privacy(client: TestClient) -> None:
    # Host creates a room
    created = client.post("/api/rooms", json={"displayName": "Ania"})
    assert created.status_code == 200
    host = created.json()
    code = host["roomCode"]
    assert len(code) == 4
    assert host["isHost"] is True
    assert host["snapshot"]["phase"] == "LOBBY"

    # Public lookup works without auth
    pub = client.get(f"/api/rooms/{code.lower()}/public")
    assert pub.status_code == 200
    assert pub.json()["playerCount"] == 1
    assert pub.json()["entryCount"] == 0

    # Second player joins with display name only (no account/password)
    joined = client.post(f"/api/rooms/{code}/join", json={"displayName": "Tomek"})
    assert joined.status_code == 200
    p2 = joined.json()
    assert p2["isHost"] is False

    # Host submits an entry
    r1 = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(host["playerToken"]),
        json={"text": "  Adam   Małysz "},
    )
    assert r1.status_code == 200
    assert r1.json()["totalEntries"] == 1
    assert len(r1.json()["myEntries"]) == 1
    assert r1.json()["myEntries"][0]["text"] == "Adam Małysz"

    # Duplicate rejected under default DONT_ALLOW policy (case/space insensitive)
    dup = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "adam małysz"},
    )
    assert dup.status_code == 409
    assert dup.json()["code"] == "DUPLICATE_ENTRY"

    # Player 2 submits own entry and NEVER sees Host's entry text
    r2 = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Pierogi"},
    )
    assert r2.status_code == 200
    snap_p2 = r2.json()
    assert snap_p2["totalEntries"] == 2
    assert [e["text"] for e in snap_p2["myEntries"]] == ["Pierogi"]
    counts = {p["displayName"]: p["entryCount"] for p in snap_p2["players"]}
    assert counts == {"Ania": 1, "Tomek": 1}

    # Player 2 cannot delete Host's entry, but can delete own entry
    host_entry_id = r1.json()["myEntries"][0]["id"]
    forbid = client.delete(
        f"/api/rooms/{code}/entries/{host_entry_id}",
        headers=auth_headers(p2["playerToken"]),
    )
    assert forbid.status_code == 403

    own_entry_id = snap_p2["myEntries"][0]["id"]
    deleted = client.delete(
        f"/api/rooms/{code}/entries/{own_entry_id}",
        headers=auth_headers(p2["playerToken"]),
    )
    assert deleted.status_code == 200
    assert deleted.json()["totalEntries"] == 1


def test_remove_silently_deduplicates_on_start(client: TestClient) -> None:
    host = client.post(
        "/api/rooms",
        json={
            "displayName": "Host",
            "settings": {
                "numberOfTeams": 2,
                "numberOfRounds": 2,
                "secondsPerTry": 30,
                "secondsSubtractedForSkip": 0,
                "duplicatePolicy": "remove_silently",
                "suggestedEntriesPerPlayer": 2,
            },
        },
    ).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Ola"}).json()

    # Both submit the same entry — allowed silently in lobby
    assert (
        client.post(
            f"/api/rooms/{code}/entries",
            headers=auth_headers(host["playerToken"]),
            json={"text": "Kraków"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/rooms/{code}/entries",
            headers=auth_headers(p2["playerToken"]),
            json={"text": "kraków"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/rooms/{code}/entries",
            headers=auth_headers(p2["playerToken"]),
            json={"text": "Wawel"},
        ).status_code
        == 200
    )

    started = client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(host["playerToken"]),
        json={"teams": [{"name": "A", "playerIds": []}, {"name": "B", "playerIds": []}]},
    )
    assert started.status_code == 200
    snap = started.json()
    assert snap["activeEntriesCount"] == 2
    assert snap["remainingEntriesInRound"] == 2
