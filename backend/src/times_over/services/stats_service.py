from collections import defaultdict

from times_over.db import Database
from times_over.errors import AppError
from times_over.models import (
    AuthorStat,
    EntryStat,
    FastestGuessStat,
    PartyAward,
    PresenterStat,
    RoomPhase,
    RoomStats,
    RoundStat,
    TeamSummary,
    TurnOutcome,
)
from times_over.services.room_service import parse_settings


class StatsService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_room_stats(self, room_id: str) -> RoomStats:
        with self.db.read() as conn:
            room = conn.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
            if not room:
                raise AppError(404, "ROOM_NOT_FOUND", "Room not found.")

            settings = parse_settings(room["settings_json"])
            phase = RoomPhase(room["phase"])
            if phase != RoomPhase.FINISHED:
                raise AppError(
                    409,
                    "GAME_NOT_FINISHED",
                    "Statistics are available once the game has finished.",
                )

            players = {
                r["id"]: r["display_name"]
                for r in conn.execute(
                    "SELECT id, display_name FROM players WHERE room_id = ?", (room_id,)
                ).fetchall()
            }

            player_team_map: dict[str, list[str]] = defaultdict(list)
            for row in conn.execute(
                "SELECT id, team_id FROM players WHERE room_id = ? AND team_id IS NOT NULL",
                (room_id,),
            ).fetchall():
                player_team_map[row["team_id"]].append(row["id"])

            team_rows = conn.execute(
                "SELECT id, position, name FROM teams WHERE room_id = ? ORDER BY position ASC",
                (room_id,),
            ).fetchall()
            teams = [
                TeamSummary(
                    id=r["id"],
                    position=r["position"],
                    name=r["name"],
                    player_ids=player_team_map.get(r["id"], []),
                )
                for r in team_rows
            ]
            teams_by_id = {t.id: t for t in teams}
            team_idx_by_id = {t.id: idx for idx, t in enumerate(teams)}

            entries = conn.execute(
                """
                SELECT id, text, author_player_id
                FROM entries
                WHERE room_id = ? AND removed_as_duplicate = 0
                """,
                (room_id,),
            ).fetchall()

            turns = conn.execute(
                "SELECT * FROM turns WHERE room_id = ? ORDER BY turn_number ASC", (room_id,)
            ).fetchall()
            turns_by_id = {t["id"]: t for t in turns}

            events = conn.execute(
                """
                SELECT te.*, e.text AS entry_text, e.author_player_id
                FROM turn_events te
                JOIN entries e ON e.id = te.entry_id
                WHERE te.room_id = ? AND te.final_outcome IS NOT NULL
                ORDER BY te.shown_at ASC
                """,
                (room_id,),
            ).fetchall()

            corrections_rows = conn.execute(
                """
                SELECT tc.changed_by_player_id
                FROM turn_corrections tc
                JOIN turn_events te ON te.id = tc.turn_event_id
                WHERE te.room_id = ?
                """,
                (room_id,),
            ).fetchall()
            corrections_count = len(corrections_rows)

        num_rounds = settings.number_of_rounds
        scores = [[0 for _ in teams] for _ in range(num_rounds)]

        total_guesses = 0
        total_skips = 0
        total_timeouts = 0

        entry_agg: dict[str, dict] = {
            e["id"]: {
                "entry_id": e["id"],
                "text": e["text"],
                "author_id": e["author_player_id"],
                "author_name": players.get(e["author_player_id"])
                if e["author_player_id"]
                else None,
                "skips": 0,
                "timeouts": 0,
                "guesses": 0,
                "total_attempts": 0,
                "total_duration_ms": 0,
                "duration_count": 0,
                "was_corrected_count": 0,
            }
            for e in entries
        }

        round_agg: dict[int, dict] = {
            r: {
                "turns": set(),
                "guesses": 0,
                "skips": 0,
                "timeouts": 0,
                "guess_durations": [],
                "corrections": 0,
            }
            for r in range(1, num_rounds + 1)
        }

        presenter_agg: dict[str, dict] = {}
        fastest_candidates: list[FastestGuessStat] = []

        for t in turns:
            if t["round_number"] in round_agg:
                round_agg[t["round_number"]]["turns"].add(t["id"])
            pid = t["presenter_player_id"]
            if pid and pid in players:
                if pid not in presenter_agg:
                    presenter_agg[pid] = {
                        "player_id": pid,
                        "display_name": players[pid],
                        "turns": set(),
                        "guessed": 0,
                        "skipped": 0,
                        "guess_durations": [],
                    }
                presenter_agg[pid]["turns"].add(t["id"])

        for ev in events:
            turn = turns_by_id.get(ev["turn_id"])
            if not turn:
                continue
            final_outcome = TurnOutcome(ev["final_outcome"])
            initial_outcome = (
                TurnOutcome(ev["initial_outcome"]) if ev["initial_outcome"] else final_outcome
            )
            dur = ev["duration_ms"]
            r_num = ev["round_number"]

            # Score uses final_outcome (after human-in-the-loop corrections),
            # while skip/timeout totals track raw initial_outcome to match hardest_entries.
            if final_outcome == TurnOutcome.GUESSED:
                total_guesses += 1
                if 1 <= r_num <= num_rounds and turn["team_id"] in team_idx_by_id:
                    scores[r_num - 1][team_idx_by_id[turn["team_id"]]] += 1
            if initial_outcome == TurnOutcome.SKIPPED:
                total_skips += 1
            elif initial_outcome == TurnOutcome.TIMEOUT:
                total_timeouts += 1

            # Entry telemetry: count skips/timeouts based on initial live outcome so
            # we know how hard the entry actually was in real time (while guesses use final).
            ea = entry_agg.get(ev["entry_id"])
            if ea is not None:
                ea["total_attempts"] += 1
                if initial_outcome == TurnOutcome.SKIPPED:
                    ea["skips"] += 1
                elif initial_outcome == TurnOutcome.TIMEOUT:
                    ea["timeouts"] += 1
                if final_outcome == TurnOutcome.GUESSED:
                    ea["guesses"] += 1
                if dur is not None:
                    ea["total_duration_ms"] += dur
                    ea["duration_count"] += 1
                if ev["was_corrected"]:
                    ea["was_corrected_count"] += 1

            # Round stats
            if r_num in round_agg:
                ra = round_agg[r_num]
                if final_outcome == TurnOutcome.GUESSED:
                    ra["guesses"] += 1
                    if dur is not None:
                        ra["guess_durations"].append(dur)
                if initial_outcome == TurnOutcome.SKIPPED:
                    ra["skips"] += 1
                elif initial_outcome == TurnOutcome.TIMEOUT:
                    ra["timeouts"] += 1
                if ev["was_corrected"]:
                    ra["corrections"] += 1

            # Presenter stats
            pid = turn["presenter_player_id"]
            if pid and pid in presenter_agg:
                pa = presenter_agg[pid]
                if final_outcome == TurnOutcome.GUESSED:
                    pa["guessed"] += 1
                    if dur is not None:
                        pa["guess_durations"].append(dur)
                else:
                    pa["skipped"] += 1

            # Fastest guesses (only live-guessed events with real duration)
            if (
                final_outcome == TurnOutcome.GUESSED
                and initial_outcome == TurnOutcome.GUESSED
                and dur is not None
                and dur > 0
            ):
                team_name = (
                    teams_by_id[turn["team_id"]].name if turn["team_id"] in teams_by_id else ""
                )
                fastest_candidates.append(
                    FastestGuessStat(
                        entry_id=ev["entry_id"],
                        text=ev["entry_text"],
                        author_name=players.get(ev["author_player_id"])
                        if ev["author_player_id"]
                        else None,
                        round_number=r_num,
                        team_name=team_name,
                        presenter_name=players.get(pid) if pid else None,
                        duration_ms=dur,
                    )
                )

        totals = [sum(scores[r][t_idx] for r in range(num_rounds)) for t_idx in range(len(teams))]
        max_total = max(totals) if totals else 0
        winners = [teams[i].name for i, total in enumerate(totals) if total == max_total and totals]

        hardest_entries = [
            EntryStat(
                entry_id=ea["entry_id"],
                text=ea["text"],
                author_name=ea["author_name"],
                skips=ea["skips"],
                timeouts=ea["timeouts"],
                guesses=ea["guesses"],
                total_attempts=ea["total_attempts"],
                total_duration_ms=ea["total_duration_ms"],
                avg_duration_ms=(
                    round(ea["total_duration_ms"] / ea["duration_count"])
                    if ea["duration_count"] > 0
                    else None
                ),
                was_corrected_count=ea["was_corrected_count"],
            )
            for ea in entry_agg.values()
        ]
        hardest_entries.sort(
            key=lambda x: (x.skips + x.timeouts, x.skips, x.total_duration_ms),
            reverse=True,
        )

        # Author stats: whose entries caused the most trouble?
        author_buckets: dict[str | None, list[dict]] = defaultdict(list)
        for ea in entry_agg.values():
            author_buckets[ea["author_id"]].append(ea)

        author_stats: list[AuthorStat] = []
        for author_id, items in author_buckets.items():
            count = len(items)
            skips_sum = sum(i["skips"] for i in items)
            timeouts_sum = sum(i["timeouts"] for i in items)
            total_dur = sum(i["total_duration_ms"] for i in items)
            total_dur_cnt = sum(i["duration_count"] for i in items)
            hardest_item = max(
                items,
                key=lambda i: (i["skips"] + i["timeouts"], i["total_duration_ms"]),
            )
            author_stats.append(
                AuthorStat(
                    player_id=author_id,
                    display_name=players.get(author_id, "—") if author_id else "—",
                    entries_count=count,
                    total_skips=skips_sum,
                    total_timeouts=timeouts_sum,
                    avg_skips_per_entry=round((skips_sum + timeouts_sum) / count, 2)
                    if count
                    else 0.0,
                    avg_solve_ms=round(total_dur / total_dur_cnt) if total_dur_cnt else None,
                    hardest_entry_text=hardest_item["text"],
                )
            )
        author_stats.sort(
            key=lambda a: (
                a.avg_skips_per_entry,
                a.total_skips + a.total_timeouts,
                a.avg_solve_ms or 0,
            ),
            reverse=True,
        )

        fastest_guesses = sorted(fastest_candidates, key=lambda g: g.duration_ms)[:8]

        round_stats = [
            RoundStat(
                round_number=r_num,
                total_turns=len(ra["turns"]),
                total_guesses=ra["guesses"],
                total_skips=ra["skips"],
                total_timeouts=ra["timeouts"],
                avg_guess_ms=(
                    round(sum(ra["guess_durations"]) / len(ra["guess_durations"]))
                    if ra["guess_durations"]
                    else None
                ),
                total_corrections=ra["corrections"],
            )
            for r_num, ra in sorted(round_agg.items())
        ]

        presenter_stats = [
            PresenterStat(
                player_id=pa["player_id"],
                display_name=pa["display_name"],
                turns_count=len(pa["turns"]),
                guessed_count=pa["guessed"],
                skipped_count=pa["skipped"],
                avg_guess_ms=(
                    round(sum(pa["guess_durations"]) / len(pa["guess_durations"]))
                    if pa["guess_durations"]
                    else None
                ),
            )
            for pa in presenter_agg.values()
        ]
        presenter_stats.sort(key=lambda p: (p.guessed_count, p.turns_count), reverse=True)

        awards = _build_party_awards(
            hardest_entries=hardest_entries,
            author_stats=author_stats,
            fastest_guesses=fastest_guesses,
            presenter_stats=presenter_stats,
            corrections_rows=corrections_rows,
            players=players,
        )

        return RoomStats(
            room_code=room["code"],
            phase=phase,
            total_rounds=num_rounds,
            total_turns=len(turns),
            total_entries=len(entries),
            total_guesses=total_guesses,
            total_skips=total_skips,
            total_timeouts=total_timeouts,
            total_corrections=corrections_count,
            teams=teams,
            scores=scores,
            totals=totals,
            winners=winners,
            awards=awards,
            hardest_entries=hardest_entries,
            author_stats=author_stats,
            fastest_guesses=fastest_guesses,
            round_stats=round_stats,
            presenter_stats=presenter_stats,
        )


def _build_party_awards(
    *,
    hardest_entries: list[EntryStat],
    author_stats: list[AuthorStat],
    fastest_guesses: list[FastestGuessStat],
    presenter_stats: list[PresenterStat],
    corrections_rows: list,
    players: dict[str, str],
) -> list[PartyAward]:
    awards: list[PartyAward] = []

    if author_stats and (author_stats[0].total_skips + author_stats[0].total_timeouts) > 0:
        top_author = author_stats[0]
        trouble = top_author.total_skips + top_author.total_timeouts
        awards.append(
            PartyAward(
                code="NIGHTMARE_MAKER",
                winner_name=top_author.display_name,
                metric_value=f"{top_author.avg_skips_per_entry:.2f}",
                params={
                    "avg": f"{top_author.avg_skips_per_entry:.2f}",
                    "skips": trouble,
                    "word": top_author.hardest_entry_text or "",
                },
            )
        )

    if hardest_entries and (hardest_entries[0].skips + hardest_entries[0].timeouts) > 0:
        hardest = hardest_entries[0]
        trouble = hardest.skips + hardest.timeouts
        awards.append(
            PartyAward(
                code="UNSTOPPABLE_WORD",
                winner_name=hardest.text,
                metric_value=str(trouble),
                params={
                    "count": trouble,
                    "author": hardest.author_name or "—",
                },
            )
        )

    if fastest_guesses:
        fastest = fastest_guesses[0]
        sec_str = f"{fastest.duration_ms / 1000:.1f}"
        awards.append(
            PartyAward(
                code="LIGHTNING_ROUND",
                winner_name=fastest.text,
                metric_value=f"{sec_str} s",
                params={
                    "seconds": sec_str,
                    "team": fastest.team_name,
                    "presenter": fastest.presenter_name or "",
                },
            )
        )

    eligible_presenters = [
        p
        for p in presenter_stats
        if (p.guessed_count + p.skipped_count) >= 2 and p.guessed_count > 0
    ]
    if eligible_presenters:
        best_presenter = max(
            eligible_presenters,
            key=lambda p: (
                p.guessed_count / (p.guessed_count + p.skipped_count),
                p.guessed_count,
            ),
        )
        total_shown = best_presenter.guessed_count + best_presenter.skipped_count
        pct = round(best_presenter.guessed_count * 100 / total_shown)
        awards.append(
            PartyAward(
                code="SHARPSHOOTER",
                winner_name=best_presenter.display_name,
                metric_value=f"{pct}%",
                params={
                    "pct": pct,
                    "guessed": best_presenter.guessed_count,
                    "total": total_shown,
                },
            )
        )

    if corrections_rows:
        editor_counts: dict[str, int] = defaultdict(int)
        for row in corrections_rows:
            pid = row["changed_by_player_id"]
            if pid and pid in players:
                editor_counts[players[pid]] += 1
        top_editor = (
            max(editor_counts.items(), key=lambda item: item[1])[0] if editor_counts else "—"
        )
        awards.append(
            PartyAward(
                code="TABLE_LAWYER",
                winner_name=top_editor,
                metric_value=str(len(corrections_rows)),
                params={"count": len(corrections_rows)},
            )
        )

    return awards
