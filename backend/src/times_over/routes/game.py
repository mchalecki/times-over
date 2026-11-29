from fastapi import APIRouter, Depends

from times_over.models import (
    RoomSnapshot,
    StartGameRequest,
    ToggleTurnEventRequest,
    TurnActionRequest,
)
from times_over.routes.deps import AppContainer, get_container, require_room_member

router = APIRouter(prefix="/api/rooms/{code}", tags=["game"])


@router.post("/start", response_model=RoomSnapshot, response_model_by_alias=True)
async def start_game(
    body: StartGameRequest,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.game_service.start_game(room["id"], player, body.teams)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post("/turns/start", response_model=RoomSnapshot, response_model_by_alias=True)
async def start_turn(
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    _, ends_at = container.game_service.start_turn(room["id"], player)
    container.realtime_service.schedule_turn_timeout(room["id"], ends_at)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post("/turns/{turn_id}/action", response_model=RoomSnapshot, response_model_by_alias=True)
async def turn_action(
    turn_id: str,
    body: TurnActionRequest,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    ends_at = container.game_service.handle_turn_action(room["id"], turn_id, player, body.action)
    if ends_at is None:
        container.realtime_service.cancel_turn_timer(room["id"])
    else:
        container.realtime_service.schedule_turn_timeout(room["id"], ends_at)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post(
    "/turns/{turn_id}/events/{event_id}/toggle",
    response_model=RoomSnapshot,
    response_model_by_alias=True,
)
async def toggle_turn_event(
    turn_id: str,
    event_id: str,
    body: ToggleTurnEventRequest | None = None,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    desired = body.guessed if body is not None else None
    container.game_service.toggle_turn_event(room["id"], turn_id, event_id, player, desired)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post("/turns/{turn_id}/close", response_model=RoomSnapshot, response_model_by_alias=True)
async def close_turn_summary(
    turn_id: str,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.game_service.close_turn_summary(room["id"], turn_id, player)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post("/turns/reopen-previous", response_model=RoomSnapshot, response_model_by_alias=True)
async def reopen_previous_turn(
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.game_service.reopen_previous_turn(room["id"], player)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post("/rounds/next", response_model=RoomSnapshot, response_model_by_alias=True)
async def advance_round(
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.game_service.advance_round(room["id"], player)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])
