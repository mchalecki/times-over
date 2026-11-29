import sqlite3
from dataclasses import dataclass

from fastapi import Header, Query, Request

from times_over.config import AppConfig
from times_over.db import Database
from times_over.services.entry_service import EntryService
from times_over.services.game_service import GameService
from times_over.services.realtime_service import RealtimeService
from times_over.services.room_service import RoomService
from times_over.services.stats_service import StatsService


@dataclass
class AppContainer:
    config: AppConfig
    db: Database
    room_service: RoomService
    entry_service: EntryService
    game_service: GameService
    stats_service: StatsService
    realtime_service: RealtimeService


def get_container(request: Request) -> AppContainer:
    return request.app.state.container


def require_room_member(
    code: str,
    request: Request,
    x_player_token: str | None = Header(default=None, alias="X-Player-Token"),
    token: str | None = Query(default=None),
) -> tuple[sqlite3.Row, sqlite3.Row]:
    container = get_container(request)
    resolved_token = x_player_token or token
    return container.room_service.authenticate(code, resolved_token)
