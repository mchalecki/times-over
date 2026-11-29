import secrets
import sqlite3
import uuid

from times_over.db import Database, now_ms
from times_over.errors import AppError
from times_over.models import (
    DuplicatePolicy,
    EndedReason,
    RoomPhase,
    TeamSetupItem,
    TurnOutcome,
    TurnStatus,
)
from times_over.services.room_service import RoomService, parse_settings


class GameService:
    def __init__(self, db: Database, room_service: RoomService) -> None:
        self.db = db
        self.room_service = room_service

    def start_game(
        self, room_id: str, player: sqlite3.Row, team_items: list[TeamSetupItem]
    ) -> None:
        if not player["is_host"]:
            raise AppError(403, "HOST_ONLY", "Only the host can start the game.")

        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] not in (RoomPhase.LOBBY.value, RoomPhase.TEAMS.value):
                raise AppError(409, "ALREADY_STARTED", "Game has already started.")

            settings = parse_settings(room["settings_json"])

            if settings.duplicate_policy == DuplicatePolicy.REMOVE_SILENTLY:
                self._deduplicate_entries_silently(conn, room_id)

            active_count = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM entries
                WHERE room_id = ? AND removed_as_duplicate = 0
                """,
                (room_id,),
            ).fetchone()["cnt"]
            if active_count < 1:
                raise AppError(400, "NO_ENTRIES", "Add at least one entry before starting.")

            if len(team_items) < 2:
                raise AppError(400, "MIN_TEAMS", "At least 2 teams are required.")

            # Replace any draft teams
            conn.execute("UPDATE players SET team_id = NULL WHERE room_id = ?", (room_id,))
            conn.execute("DELETE FROM teams WHERE room_id = ?", (room_id,))

            valid_player_ids = {
                r["id"]
                for r in conn.execute(
                    "SELECT id FROM players WHERE room_id = ?", (room_id,)
                ).fetchall()
            }
            assigned_players: set[str] = set()

            for idx, item in enumerate(team_items):
                team_id = str(uuid.uuid4())
                name = item.name.strip() or f"Team {idx + 1}"
                conn.execute(
                    "INSERT INTO teams (id, room_id, position, name) VALUES (?, ?, ?, ?)",
                    (team_id, room_id, idx, name),
                )
                for pid in item.player_ids:
                    if pid in valid_player_ids and pid not in assigned_players:
                        conn.execute(
                            "UPDATE players SET team_id = ? WHERE id = ?",
                            (team_id, pid),
                        )
                        assigned_players.add(pid)

            settings.number_of_teams = len(team_items)
            conn.execute(
                """
                UPDATE rooms
                SET phase = 'PLAYING',
                    settings_json = ?,
                    current_round = 1,
                    active_team_index = 0,
                    active_turn_id = NULL,
                    updated_at = ?
                WHERE id = ?
                """,
                (settings.model_dump_json(by_alias=True), ts, room_id),
            )

    def _deduplicate_entries_silently(self, conn: sqlite3.Connection, room_id: str) -> None:
        rows = conn.execute(
            """
            SELECT id, normalized_text
            FROM entries
            WHERE room_id = ? AND removed_as_duplicate = 0
            ORDER BY created_at ASC, id ASC
            """,
            (room_id,),
        ).fetchall()
        seen: set[str] = set()
        for row in rows:
            if row["normalized_text"] in seen:
                conn.execute(
                    "UPDATE entries SET removed_as_duplicate = 1 WHERE id = ?",
                    (row["id"],),
                )
            else:
                seen.add(row["normalized_text"])

    def start_turn(self, room_id: str, player: sqlite3.Row) -> tuple[str, int]:
        """Start a turn; returns (turn_id, ends_at_ms)."""
        self.room_service._expire_active_turn_if_needed(room_id)

        ts = now_ms()
        turn_id = str(uuid.uuid4())

        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] != RoomPhase.PLAYING.value:
                raise AppError(409, "INVALID_PHASE", "Game is not in the PLAYING phase.")
            if room["active_turn_id"] is not None:
                raise AppError(
                    409, "TURN_ALREADY_ACTIVE", "A turn is already active or in summary."
                )

            teams = conn.execute(
                "SELECT id, position FROM teams WHERE room_id = ? ORDER BY position ASC",
                (room_id,),
            ).fetchall()
            if not teams:
                raise AppError(409, "NO_TEAMS", "Teams are not configured.")

            team_row = teams[room["active_team_index"] % len(teams)]
            settings = parse_settings(room["settings_json"])
            current_round = room["current_round"]

            available = self._get_available_entries(conn, room_id, current_round, turn_id=None)
            if not available:
                raise AppError(409, "NO_ENTRIES_LEFT", "No entries left in this round.")

            last_turn_num = conn.execute(
                "SELECT COALESCE(MAX(turn_number), 0) AS max_num FROM turns WHERE room_id = ?",
                (room_id,),
            ).fetchone()["max_num"]

            duration_ms = settings.seconds_per_try * 1000
            ends_at = ts + duration_ms

            conn.execute(
                """
                INSERT INTO turns (
                    id, room_id, round_number, turn_number, team_id, presenter_player_id,
                    status, duration_ms, penalty_ms, started_at, ends_at, ended_at, ended_reason
                ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, 0, ?, ?, NULL, NULL)
                """,
                (
                    turn_id,
                    room_id,
                    current_round,
                    last_turn_num + 1,
                    team_row["id"],
                    player["id"],
                    duration_ms,
                    ts,
                    ends_at,
                ),
            )

            picked_entry_id = secrets.choice(available)
            conn.execute(
                """
                INSERT INTO turn_events (
                    id, turn_id, room_id, round_number, entry_id, sequence_index,
                    initial_outcome, final_outcome, was_corrected,
                    shown_at, resolved_at, duration_ms
                ) VALUES (?, ?, ?, ?, ?, 0, NULL, NULL, 0, ?, NULL, NULL)
                """,
                (str(uuid.uuid4()), turn_id, room_id, current_round, picked_entry_id, ts),
            )
            conn.execute(
                "UPDATE rooms SET active_turn_id = ?, updated_at = ? WHERE id = ?",
                (turn_id, ts, room_id),
            )

        return turn_id, ends_at

    def handle_turn_action(
        self, room_id: str, turn_id: str, player: sqlite3.Row, action: str
    ) -> int | None:
        """
        Handle GUESS, SKIP, END_EARLY, or TAKEOVER on an active turn.
        Returns updated ends_at_ms if turn remains ACTIVE, or None if turn ended.
        """
        if self.room_service._expire_active_turn_if_needed(room_id):
            return None

        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room or room["active_turn_id"] != turn_id:
                raise AppError(409, "TURN_NOT_ACTIVE", "This turn is no longer active.")

            turn = conn.execute("SELECT * FROM turns WHERE id = ?", (turn_id,)).fetchone()
            if not turn or turn["status"] != TurnStatus.ACTIVE.value:
                raise AppError(409, "TURN_NOT_ACTIVE", "This turn is not active.")

            is_presenter = turn["presenter_player_id"] == player["id"]
            is_host = bool(player["is_host"])

            if action == "TAKEOVER":
                if not is_host:
                    raise AppError(403, "HOST_ONLY", "Only the host can take over a turn.")
                conn.execute(
                    "UPDATE turns SET presenter_player_id = ? WHERE id = ?",
                    (player["id"], turn_id),
                )
                conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))
                return turn["ends_at"]

            if not (is_presenter or is_host):
                raise AppError(
                    403,
                    "NOT_PRESENTER",
                    "Only the active presenter or host can perform turn actions.",
                )

            open_event = conn.execute(
                """
                SELECT * FROM turn_events
                WHERE turn_id = ? AND final_outcome IS NULL
                ORDER BY sequence_index DESC
                LIMIT 1
                """,
                (turn_id,),
            ).fetchone()

            if action == "END_EARLY":
                if open_event is not None:
                    dur = max(0, ts - open_event["shown_at"])
                    conn.execute(
                        """
                        UPDATE turn_events
                        SET initial_outcome = 'SKIPPED',
                            final_outcome = 'SKIPPED',
                            resolved_at = ?,
                            duration_ms = ?
                        WHERE id = ?
                        """,
                        (ts, dur, open_event["id"]),
                    )
                conn.execute(
                    """
                    UPDATE turns
                    SET status = 'SUMMARY', ended_at = ?, ended_reason = ?
                    WHERE id = ?
                    """,
                    (ts, EndedReason.MANUAL.value, turn_id),
                )
                conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))
                return None

            if open_event is None:
                raise AppError(409, "NO_ACTIVE_ENTRY", "There is no active entry in this turn.")

            outcome = TurnOutcome.GUESSED if action == "GUESS" else TurnOutcome.SKIPPED
            dur = max(0, ts - open_event["shown_at"])
            conn.execute(
                """
                UPDATE turn_events
                SET initial_outcome = ?,
                    final_outcome = ?,
                    resolved_at = ?,
                    duration_ms = ?
                WHERE id = ?
                """,
                (outcome.value, outcome.value, ts, dur, open_event["id"]),
            )

            ends_at = turn["ends_at"]
            penalty_ms = turn["penalty_ms"]
            if outcome == TurnOutcome.SKIPPED:
                settings = parse_settings(room["settings_json"])
                if settings.seconds_subtracted_for_skip > 0:
                    penalty_delta = settings.seconds_subtracted_for_skip * 1000
                    penalty_ms += penalty_delta
                    ends_at = max(ts, ends_at - penalty_delta)
                    conn.execute(
                        "UPDATE turns SET penalty_ms = ?, ends_at = ? WHERE id = ?",
                        (penalty_ms, ends_at, turn_id),
                    )
                    if ends_at <= ts:
                        conn.execute(
                            """
                            UPDATE turns
                            SET status = 'SUMMARY', ended_at = ?, ended_reason = 'TIMEOUT'
                            WHERE id = ?
                            """,
                            (ts, turn_id),
                        )
                        conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))
                        return None

            available = self._get_available_entries(
                conn, room_id, turn["round_number"], turn_id=turn_id
            )
            if not available:
                conn.execute(
                    """
                    UPDATE turns
                    SET status = 'SUMMARY', ended_at = ?, ended_reason = 'DECK_EMPTY'
                    WHERE id = ?
                    """,
                    (ts, turn_id),
                )
                conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))
                return None

            next_seq = open_event["sequence_index"] + 1
            picked_entry_id = secrets.choice(available)
            conn.execute(
                """
                INSERT INTO turn_events (
                    id, turn_id, room_id, round_number, entry_id, sequence_index,
                    initial_outcome, final_outcome, was_corrected,
                    shown_at, resolved_at, duration_ms
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, NULL, 0, ?, NULL, NULL)
                """,
                (
                    str(uuid.uuid4()),
                    turn_id,
                    room_id,
                    turn["round_number"],
                    picked_entry_id,
                    next_seq,
                    ts,
                ),
            )
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))
            return ends_at

    def toggle_turn_event(
        self,
        room_id: str,
        turn_id: str,
        event_id: str,
        player: sqlite3.Row,
        guessed: bool | None = None,
    ) -> None:
        """Human-in-the-loop toggle of an entry outcome during turn summary."""
        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room or room["active_turn_id"] != turn_id:
                raise AppError(409, "TURN_NOT_IN_SUMMARY", "Turn is not open for review.")

            turn = conn.execute("SELECT * FROM turns WHERE id = ?", (turn_id,)).fetchone()
            if not turn or turn["status"] != TurnStatus.SUMMARY.value:
                raise AppError(409, "TURN_NOT_IN_SUMMARY", "Turn is not in summary mode.")

            if turn["presenter_player_id"] != player["id"] and not player["is_host"]:
                raise AppError(
                    403, "FORBIDDEN", "Only the presenter or host can edit turn results."
                )

            event = conn.execute(
                "SELECT * FROM turn_events WHERE id = ? AND turn_id = ?",
                (event_id, turn_id),
            ).fetchone()
            if not event or event["final_outcome"] is None:
                raise AppError(404, "EVENT_NOT_FOUND", "Turn event not found.")

            current_outcome = TurnOutcome(event["final_outcome"])
            initial_outcome = TurnOutcome(event["initial_outcome"])

            want_guessed = current_outcome != TurnOutcome.GUESSED if guessed is None else guessed

            if want_guessed:
                new_outcome = TurnOutcome.GUESSED
            else:
                new_outcome = (
                    initial_outcome
                    if initial_outcome in (TurnOutcome.SKIPPED, TurnOutcome.TIMEOUT)
                    else TurnOutcome.SKIPPED
                )

            if new_outcome == current_outcome:
                return

            was_corrected = 1 if new_outcome != initial_outcome else 0
            conn.execute(
                """
                UPDATE turn_events
                SET final_outcome = ?, was_corrected = ?
                WHERE id = ?
                """,
                (new_outcome.value, was_corrected, event_id),
            )
            conn.execute(
                """
                INSERT INTO turn_corrections (
                    id, turn_event_id, changed_by_player_id,
                    previous_outcome, new_outcome, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    event_id,
                    player["id"],
                    current_outcome.value,
                    new_outcome.value,
                    ts,
                ),
            )
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))

    def close_turn_summary(self, room_id: str, turn_id: str, player: sqlite3.Row) -> None:
        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room or room["active_turn_id"] != turn_id:
                raise AppError(409, "TURN_NOT_IN_SUMMARY", "Turn is not open for review.")

            turn = conn.execute("SELECT * FROM turns WHERE id = ?", (turn_id,)).fetchone()
            if not turn or turn["status"] != TurnStatus.SUMMARY.value:
                raise AppError(409, "TURN_NOT_IN_SUMMARY", "Turn is not in summary mode.")

            if turn["presenter_player_id"] != player["id"] and not player["is_host"]:
                raise AppError(403, "FORBIDDEN", "Only the presenter or host can finish the turn.")

            team_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM teams WHERE room_id = ?", (room_id,)
            ).fetchone()["cnt"]
            next_team_index = (room["active_team_index"] + 1) % max(1, team_count)

            conn.execute("UPDATE turns SET status = 'COMPLETED' WHERE id = ?", (turn_id,))

            remaining = self._get_available_entries(
                conn, room_id, room["current_round"], turn_id=None
            )
            next_phase = RoomPhase.PLAYING.value if remaining else RoomPhase.ROUND_SUMMARY.value

            conn.execute(
                """
                UPDATE rooms
                SET phase = ?,
                    active_team_index = ?,
                    active_turn_id = NULL,
                    updated_at = ?
                WHERE id = ?
                """,
                (next_phase, next_team_index, ts, room_id),
            )

    def reopen_previous_turn(self, room_id: str, player: sqlite3.Row) -> None:
        """Reopen the latest completed turn in the current round (from WAITING or ROUND_SUMMARY)."""
        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")

            if room["phase"] not in (RoomPhase.PLAYING.value, RoomPhase.ROUND_SUMMARY.value):
                raise AppError(409, "INVALID_PHASE", "Cannot review previous turn in this phase.")
            if room["active_turn_id"] is not None:
                raise AppError(409, "TURN_ALREADY_ACTIVE", "A turn is currently open.")

            last_turn = conn.execute(
                """
                SELECT * FROM turns
                WHERE room_id = ? AND round_number = ? AND status = 'COMPLETED'
                ORDER BY turn_number DESC
                LIMIT 1
                """,
                (room_id, room["current_round"]),
            ).fetchone()
            if not last_turn:
                raise AppError(
                    404, "NO_PREVIOUS_TURN", "No completed turn in this round to review."
                )

            if last_turn["presenter_player_id"] != player["id"] and not player["is_host"]:
                raise AppError(
                    403,
                    "FORBIDDEN",
                    "Only the previous presenter or host can reopen the previous turn.",
                )

            team = conn.execute(
                "SELECT position FROM teams WHERE id = ?", (last_turn["team_id"],)
            ).fetchone()
            team_pos = team["position"] if team else 0

            conn.execute("UPDATE turns SET status = 'SUMMARY' WHERE id = ?", (last_turn["id"],))
            conn.execute(
                """
                UPDATE rooms
                SET phase = 'PLAYING',
                    active_team_index = ?,
                    active_turn_id = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (team_pos, last_turn["id"], ts, room_id),
            )

    def advance_round(self, room_id: str, player: sqlite3.Row) -> None:
        if not player["is_host"]:
            raise AppError(403, "HOST_ONLY", "Only the host can advance to the next round.")

        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] != RoomPhase.ROUND_SUMMARY.value:
                raise AppError(409, "INVALID_PHASE", "Round is not finished yet.")

            settings = parse_settings(room["settings_json"])
            if room["current_round"] >= settings.number_of_rounds:
                conn.execute(
                    "UPDATE rooms SET phase = 'FINISHED', updated_at = ? WHERE id = ?",
                    (ts, room_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE rooms
                    SET phase = 'PLAYING',
                        current_round = current_round + 1,
                        active_turn_id = NULL,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (ts, room_id),
                )

    def _get_available_entries(
        self,
        conn: sqlite3.Connection,
        room_id: str,
        round_number: int,
        turn_id: str | None,
    ) -> list[str]:
        if turn_id is None:
            rows = conn.execute(
                """
                SELECT e.id
                FROM entries e
                WHERE e.room_id = ?
                  AND e.removed_as_duplicate = 0
                  AND e.id NOT IN (
                      SELECT te.entry_id
                      FROM turn_events te
                      WHERE te.room_id = ?
                        AND te.round_number = ?
                        AND te.final_outcome = 'GUESSED'
                  )
                """,
                (room_id, room_id, round_number),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT e.id
                FROM entries e
                WHERE e.room_id = ?
                  AND e.removed_as_duplicate = 0
                  AND e.id NOT IN (
                      SELECT te.entry_id
                      FROM turn_events te
                      WHERE te.room_id = ?
                        AND te.round_number = ?
                        AND te.final_outcome = 'GUESSED'
                  )
                  AND e.id NOT IN (
                      SELECT te2.entry_id
                      FROM turn_events te2
                      WHERE te2.turn_id = ?
                  )
                """,
                (room_id, room_id, round_number, turn_id),
            ).fetchall()
        return [r["id"] for r in rows]
