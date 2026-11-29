import sqlite3
import uuid

from times_over.db import Database, now_ms
from times_over.errors import AppError
from times_over.models import DuplicatePolicy, OwnEntry, RoomPhase
from times_over.services.duplicate_detector import (
    DuplicateDetector,
    ExistingEntryCandidate,
    FuzzyDuplicateDetector,
    normalize_entry_text,
)
from times_over.services.room_service import parse_settings


class EntryService:
    def __init__(
        self,
        db: Database,
        duplicate_detector: DuplicateDetector | None = None,
    ) -> None:
        self.db = db
        self.duplicate_detector: DuplicateDetector = duplicate_detector or FuzzyDuplicateDetector()

    def add_entry(
        self,
        room_id: str,
        player: sqlite3.Row,
        text: str,
        *,
        allow_similar: bool = False,
    ) -> OwnEntry:
        clean_text = " ".join(text.strip().split())
        if not clean_text:
            raise AppError(400, "EMPTY_ENTRY", "Entry text cannot be empty.")

        normalized = normalize_entry_text(clean_text)
        ts = now_ms()
        entry_id = str(uuid.uuid4())

        with self.db.transaction() as conn:
            room = conn.execute(
                "SELECT phase, settings_json FROM rooms WHERE id = ?", (room_id,)
            ).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] != RoomPhase.LOBBY.value:
                raise AppError(
                    409,
                    "ENTRIES_LOCKED",
                    "Entries can only be added while the room is in the lobby.",
                )

            settings = parse_settings(room["settings_json"])
            if settings.duplicate_policy == DuplicatePolicy.DONT_ALLOW:
                existing = self._load_active_candidates(conn, room_id)
                match = self.duplicate_detector.find_match(clean_text, existing)
                if match is not None:
                    if match.reason == "EXACT":
                        raise AppError(
                            409,
                            "DUPLICATE_ENTRY",
                            "This entry is already in the deck.",
                        )
                    if match.reason == "NEAR_DUPLICATE" and not allow_similar:
                        # Anti-spoiler: never reveal which existing entry matched.
                        raise AppError(
                            409,
                            "NEAR_DUPLICATE_ENTRY",
                            "A very similar entry is already in the deck.",
                        )

            conn.execute(
                """
                INSERT INTO entries (
                    id, room_id, author_player_id, text, normalized_text,
                    removed_as_duplicate, created_at
                ) VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (entry_id, room_id, player["id"], clean_text, normalized, ts),
            )
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))

        return OwnEntry(id=entry_id, text=clean_text, created_at=ts)

    def update_entry(self, room_id: str, player: sqlite3.Row, entry_id: str, new_text: str) -> None:
        """Fix typos in LOBBY (author/host) or mid-game for already-revealed entries (host only)."""
        clean_text = " ".join(new_text.strip().split())
        if not clean_text:
            raise AppError(400, "EMPTY_ENTRY", "Entry text cannot be empty.")
        normalized = normalize_entry_text(clean_text)
        ts = now_ms()

        with self.db.transaction() as conn:
            room = conn.execute(
                "SELECT phase, settings_json FROM rooms WHERE id = ?", (room_id,)
            ).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")

            entry = conn.execute(
                "SELECT * FROM entries WHERE id = ? AND room_id = ?",
                (entry_id, room_id),
            ).fetchone()
            if not entry:
                raise AppError(404, "ENTRY_NOT_FOUND", "Entry not found.")

            phase = RoomPhase(room["phase"])
            if phase == RoomPhase.LOBBY:
                if entry["author_player_id"] != player["id"] and not player["is_host"]:
                    raise AppError(403, "FORBIDDEN", "You can only edit your own entries.")
                settings = parse_settings(room["settings_json"])
                if settings.duplicate_policy == DuplicatePolicy.DONT_ALLOW:
                    others = self._load_active_candidates(conn, room_id, exclude_id=entry_id)
                    match = self.duplicate_detector.find_match(clean_text, others)
                    if match is not None and match.reason == "EXACT":
                        raise AppError(
                            409,
                            "DUPLICATE_ENTRY",
                            "This entry is already in the deck.",
                        )
            elif phase in (RoomPhase.PLAYING, RoomPhase.ROUND_SUMMARY):
                if not player["is_host"]:
                    raise AppError(403, "HOST_ONLY", "Only the host can edit entries mid-game.")
                revealed = conn.execute(
                    "SELECT 1 FROM turn_events WHERE room_id = ? AND entry_id = ? LIMIT 1",
                    (room_id, entry_id),
                ).fetchone()
                if not revealed:
                    raise AppError(
                        403,
                        "ENTRY_NOT_REVEALED",
                        "Only entries already shown in a turn can be edited mid-game.",
                    )
            else:
                raise AppError(409, "ENTRIES_LOCKED", "Entries cannot be edited in this phase.")

            conn.execute(
                "UPDATE entries SET text = ?, normalized_text = ? WHERE id = ?",
                (clean_text, normalized, entry_id),
            )
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))

    def remove_midgame_entry(self, room_id: str, player: sqlite3.Row, entry_id: str) -> None:
        """Soft-remove a broken or near-duplicate entry already revealed during gameplay."""
        if not player["is_host"]:
            raise AppError(403, "HOST_ONLY", "Only the host can remove entries mid-game.")
        ts = now_ms()

        with self.db.transaction() as conn:
            room = conn.execute("SELECT phase FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] not in (RoomPhase.PLAYING.value, RoomPhase.ROUND_SUMMARY.value):
                raise AppError(
                    409,
                    "INVALID_PHASE",
                    "Mid-game entry removal is only available during gameplay.",
                )

            entry = conn.execute(
                "SELECT id FROM entries WHERE id = ? AND room_id = ?",
                (entry_id, room_id),
            ).fetchone()
            if not entry:
                raise AppError(404, "ENTRY_NOT_FOUND", "Entry not found.")

            revealed = conn.execute(
                "SELECT 1 FROM turn_events WHERE room_id = ? AND entry_id = ? LIMIT 1",
                (room_id, entry_id),
            ).fetchone()
            if not revealed:
                raise AppError(
                    403,
                    "ENTRY_NOT_REVEALED",
                    "Only entries already shown in a turn can be removed mid-game.",
                )

            conn.execute(
                "UPDATE entries SET removed_as_duplicate = 1 WHERE id = ?",
                (entry_id,),
            )
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))

    def delete_entry(self, room_id: str, player: sqlite3.Row, entry_id: str) -> None:
        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT phase FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] != RoomPhase.LOBBY.value:
                raise AppError(409, "ENTRIES_LOCKED", "Entries can only be deleted in the lobby.")

            entry = conn.execute(
                "SELECT id, author_player_id FROM entries WHERE id = ? AND room_id = ?",
                (entry_id, room_id),
            ).fetchone()
            if not entry:
                raise AppError(404, "ENTRY_NOT_FOUND", "Entry not found.")
            if entry["author_player_id"] != player["id"] and not player["is_host"]:
                raise AppError(403, "FORBIDDEN", "You can only delete your own entries.")

            conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))

    def clear_all_entries(self, room_id: str, player: sqlite3.Row) -> None:
        if not player["is_host"]:
            raise AppError(403, "HOST_ONLY", "Only the host can clear all entries.")
        ts = now_ms()
        with self.db.transaction() as conn:
            room = conn.execute("SELECT phase FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")
            if room["phase"] != RoomPhase.LOBBY.value:
                raise AppError(409, "ENTRIES_LOCKED", "Entries can only be cleared in the lobby.")

            conn.execute("DELETE FROM entries WHERE room_id = ?", (room_id,))
            conn.execute("UPDATE rooms SET updated_at = ? WHERE id = ?", (ts, room_id))

    def _load_active_candidates(
        self,
        conn: sqlite3.Connection,
        room_id: str,
        *,
        exclude_id: str | None = None,
    ) -> list[ExistingEntryCandidate]:
        if exclude_id is None:
            rows = conn.execute(
                """
                SELECT id, text, normalized_text
                FROM entries
                WHERE room_id = ? AND removed_as_duplicate = 0
                """,
                (room_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, text, normalized_text
                FROM entries
                WHERE room_id = ? AND removed_as_duplicate = 0 AND id != ?
                """,
                (room_id, exclude_id),
            ).fetchall()
        return [
            ExistingEntryCandidate(
                entry_id=r["id"], text=r["text"], normalized_text=r["normalized_text"]
            )
            for r in rows
        ]
