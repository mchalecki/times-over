from fastapi.testclient import TestClient

from conftest import auth_headers


def test_fuzzy_near_duplicate_detection_anti_spoiler_and_override(client: TestClient) -> None:
    host = client.post("/api/rooms", json={"displayName": "Ania"}).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Tomek"}).json()

    assert (
        client.post(
            f"/api/rooms/{code}/entries",
            headers=auth_headers(host["playerToken"]),
            json={"text": "Adam Małysz"},
        ).status_code
        == 200
    )

    # Diacritic-only difference treated as EXACT duplicate
    res_diacritic = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Adam Malysz"},
    )
    assert res_diacritic.status_code == 409
    assert res_diacritic.json()["code"] == "DUPLICATE_ENTRY"

    # Surname subset / inflection detected as NEAR_DUPLICATE without spoiling the existing word!
    res_near = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Małysza"},
    )
    assert res_near.status_code == 409
    assert res_near.json()["code"] == "NEAR_DUPLICATE_ENTRY"
    assert "Adam" not in res_near.text

    # Typo detected as NEAR_DUPLICATE
    res_typo = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Adam Malyssz"},
    )
    assert res_typo.status_code == 409
    assert res_typo.json()["code"] == "NEAR_DUPLICATE_ENTRY"

    # Player can explicitly confirm allowSimilar=True when false positive
    res_override = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Małysza", "allowSimilar": True},
    )
    assert res_override.status_code == 200
    assert res_override.json()["activeEntriesCount"] == 2

    # Unrelated entry passes smoothly
    res_ok = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Sernik"},
    )
    assert res_ok.status_code == 200


def test_lobby_and_midgame_typo_edit_and_duplicate_removal(client: TestClient) -> None:
    host = client.post(
        "/api/rooms",
        json={
            "displayName": "Ania",
            "settings": {
                "numberOfTeams": 2,
                "numberOfRounds": 2,
                "secondsPerTry": 30,
                "secondsSubtractedForSkip": 0,
                "duplicatePolicy": "dont_allow",
                "suggestedEntriesPerPlayer": 2,
            },
        },
    ).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Tomek"}).json()

    # Add two entries (one with typo, one to stay unseen at first)
    r1 = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Krakoww"},
    ).json()
    e1_id = r1["myEntries"][0]["id"]

    # Author edits typo in lobby
    edited_lobby = client.patch(
        f"/api/rooms/{code}/entries/{e1_id}",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Krakow"},
    )
    assert edited_lobby.status_code == 200
    assert edited_lobby.json()["myEntries"][0]["text"] == "Krakow"

    # Non-author cannot edit Host's entry in lobby
    forbid_lobby = client.patch(
        f"/api/rooms/{code}/entries/{e1_id}",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Hack"},
    )
    assert forbid_lobby.status_code == 403

    r2 = client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Pierogi"},
    ).json()
    e2_id = r2["myEntries"][0]["id"]

    # Start game
    client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(host["playerToken"]),
        json={"teams": [{"name": "A"}, {"name": "B"}]},
    )

    # Anti-spoiler: Host CANNOT edit or remove an unrevealed entry before any turn shows it
    unseen_edit = client.patch(
        f"/api/rooms/{code}/entries/{e1_id}",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Kraków"},
    )
    assert unseen_edit.status_code == 403
    assert unseen_edit.json()["code"] == "ENTRY_NOT_REVEALED"

    # Start turn -> 1 entry is revealed, end early -> SUMMARY
    started = client.post(
        f"/api/rooms/{code}/turns/start", headers=auth_headers(host["playerToken"])
    ).json()
    turn_id = started["activeTurn"]["id"]
    shown_text = started["activeTurn"]["currentEntry"]["text"]
    shown_entry_id = e1_id if shown_text == "Krakow" else e2_id
    unshown_entry_id = e2_id if shown_entry_id == e1_id else e1_id

    summary = client.post(
        f"/api/rooms/{code}/turns/{turn_id}/action",
        headers=auth_headers(host["playerToken"]),
        json={"action": "END_EARLY"},
    ).json()
    assert summary["activeTurn"]["status"] == "SUMMARY"

    # Still blocked from removing the unshown entry
    assert (
        client.post(
            f"/api/rooms/{code}/entries/{unshown_entry_id}/remove",
            headers=auth_headers(host["playerToken"]),
        ).status_code
        == 403
    )

    # Host CAN fix typo on the revealed entry
    fixed = client.patch(
        f"/api/rooms/{code}/entries/{shown_entry_id}",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Poprawione Hasło"},
    )
    assert fixed.status_code == 200
    assert fixed.json()["activeTurn"]["events"][0]["text"] == "Poprawione Hasło"

    # Host CAN remove revealed duplicate entry mid-game -> drops remaining count by 1
    removed = client.post(
        f"/api/rooms/{code}/entries/{shown_entry_id}/remove",
        headers=auth_headers(host["playerToken"]),
    )
    assert removed.status_code == 200
    snap = removed.json()
    assert snap["activeTurn"]["events"][0]["entryRemoved"] is True
    assert snap["remainingEntriesInRound"] == 1
    assert snap["activeEntriesCount"] == 1


def test_host_transfer_lobby_kick_and_emergency_claim(client: TestClient) -> None:
    host = client.post("/api/rooms", json={"displayName": "Ania"}).json()
    code = host["roomCode"]
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Tomek"}).json()
    p3 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Duch"}).json()

    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p3["playerToken"]),
        json={"text": "Śmieciowe hasło"},
    )

    # Host kicks ghost player and deletes their entries
    kicked = client.delete(
        f"/api/rooms/{code}/players/{p3['playerId']}?deleteEntries=true",
        headers=auth_headers(host["playerToken"]),
    )
    assert kicked.status_code == 200
    assert len(kicked.json()["players"]) == 2
    assert kicked.json()["totalEntries"] == 0

    # Kicked player's token is now invalid
    assert (
        client.get(f"/api/rooms/{code}/state", headers=auth_headers(p3["playerToken"])).status_code
        == 401
    )

    # Host cannot kick themselves
    assert (
        client.delete(
            f"/api/rooms/{code}/players/{host['playerId']}",
            headers=auth_headers(host["playerToken"]),
        ).status_code
        == 400
    )

    # Emergency claim blocked while host is active
    assert (
        client.post(
            f"/api/rooms/{code}/claim-host", headers=auth_headers(p2["playerToken"])
        ).status_code
        == 409
    )

    # Transfer host to Player 2
    transferred = client.post(
        f"/api/rooms/{code}/players/{p2['playerId']}/make-host",
        headers=auth_headers(host["playerToken"]),
    )
    assert transferred.status_code == 200
    assert transferred.json()["me"]["isHost"] is False

    # Now Player 2 is host; simulate Player 2 going offline (> 90s ago) and Ania reclaiming host
    with client.app.state.container.db.transaction() as conn:
        conn.execute(
            "UPDATE players SET last_seen_at = last_seen_at - 120000 WHERE id = ?",
            (p2["playerId"],),
        )

    ania_state = client.get(
        f"/api/rooms/{code}/state", headers=auth_headers(host["playerToken"])
    ).json()
    assert ania_state["canClaimHost"] is True

    claimed = client.post(
        f"/api/rooms/{code}/claim-host", headers=auth_headers(host["playerToken"])
    )
    assert claimed.status_code == 200
    assert claimed.json()["me"]["isHost"] is True


def test_instant_rematch_and_party_awards(client: TestClient) -> None:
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
    p2 = client.post(f"/api/rooms/{code}/join", json={"displayName": "Tomek"}).json()

    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(host["playerToken"]),
        json={"text": "Kot"},
    )
    client.post(
        f"/api/rooms/{code}/entries",
        headers=auth_headers(p2["playerToken"]),
        json={"text": "Skomplikowane"},
    )
    client.post(
        f"/api/rooms/{code}/start",
        headers=auth_headers(host["playerToken"]),
        json={
            "teams": [
                {"name": "Czerwoni", "playerIds": [host["playerId"]]},
                {"name": "Niebiescy", "playerIds": [p2["playerId"]]},
            ]
        },
    )

    # Rematch blocked before game finishes
    assert (
        client.post(
            f"/api/rooms/{code}/rematch", headers=auth_headers(host["playerToken"])
        ).status_code
        == 409
    )

    # Play 1 turn: skip 1st, guess 2nd -> toggle skipped to guessed (correction!) -> finish
    t1 = client.post(
        f"/api/rooms/{code}/turns/start", headers=auth_headers(host["playerToken"])
    ).json()
    turn_id = t1["activeTurn"]["id"]
    client.post(
        f"/api/rooms/{code}/turns/{turn_id}/action",
        headers=auth_headers(host["playerToken"]),
        json={"action": "SKIP"},
    )
    summary = client.post(
        f"/api/rooms/{code}/turns/{turn_id}/action",
        headers=auth_headers(host["playerToken"]),
        json={"action": "GUESS"},
    ).json()
    skipped_ev_id = summary["activeTurn"]["events"][0]["eventId"]
    client.post(
        f"/api/rooms/{code}/turns/{turn_id}/events/{skipped_ev_id}/toggle",
        headers=auth_headers(host["playerToken"]),
        json={"guessed": True},
    )
    client.post(
        f"/api/rooms/{code}/turns/{turn_id}/close",
        headers=auth_headers(host["playerToken"]),
    )
    client.post(f"/api/rooms/{code}/rounds/next", headers=auth_headers(host["playerToken"]))

    # Verify Party Awards are computed in stats
    stats = client.get(f"/api/rooms/{code}/stats", headers=auth_headers(host["playerToken"])).json()
    award_codes = {a["code"] for a in stats["awards"]}
    assert "NIGHTMARE_MAKER" in award_codes
    assert "UNSTOPPABLE_WORD" in award_codes
    assert "SHARPSHOOTER" in award_codes
    assert "TABLE_LAWYER" in award_codes

    # Host triggers Instant Rematch
    rematch_res = client.post(
        f"/api/rooms/{code}/rematch", headers=auth_headers(host["playerToken"])
    )
    assert rematch_res.status_code == 200
    new_code = rematch_res.json()["rematchRoomCode"]
    assert new_code is not None and new_code != code

    # Idempotent second call returns the same rematch code
    rematch_res_2 = client.post(
        f"/api/rooms/{code}/rematch", headers=auth_headers(host["playerToken"])
    )
    assert rematch_res_2.json()["rematchRoomCode"] == new_code

    # BOTH players authenticate seamlessly on the rematch room with their existing tokens!
    host_new = client.get(f"/api/rooms/{new_code}/state", headers=auth_headers(host["playerToken"]))
    assert host_new.status_code == 200
    host_snap = host_new.json()
    assert host_snap["phase"] == "LOBBY"
    assert host_snap["parentRoomCode"] == code
    assert host_snap["me"]["isHost"] is True
    assert len(host_snap["players"]) == 2
    assert [t["name"] for t in host_snap["teams"]] == ["Czerwoni", "Niebiescy"]

    p2_new = client.get(f"/api/rooms/{new_code}/state", headers=auth_headers(p2["playerToken"]))
    assert p2_new.status_code == 200
    assert p2_new.json()["me"]["displayName"] == "Tomek"
    assert p2_new.json()["me"]["isHost"] is False
