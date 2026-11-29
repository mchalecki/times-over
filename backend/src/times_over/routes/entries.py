from fastapi import APIRouter, Depends

from times_over.models import AddEntryRequest, RoomSnapshot, UpdateEntryRequest
from times_over.routes.deps import AppContainer, get_container, require_room_member

router = APIRouter(prefix="/api/rooms/{code}/entries", tags=["entries"])


@router.post("", response_model=RoomSnapshot, response_model_by_alias=True)
async def add_entry(
    body: AddEntryRequest,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.entry_service.add_entry(
        room["id"], player, body.text, allow_similar=body.allow_similar
    )
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.patch("/{entry_id}", response_model=RoomSnapshot, response_model_by_alias=True)
async def update_entry(
    entry_id: str,
    body: UpdateEntryRequest,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.entry_service.update_entry(room["id"], player, entry_id, body.text)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.post("/{entry_id}/remove", response_model=RoomSnapshot, response_model_by_alias=True)
async def remove_midgame_entry(
    entry_id: str,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.entry_service.remove_midgame_entry(room["id"], player, entry_id)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.delete("/{entry_id}", response_model=RoomSnapshot, response_model_by_alias=True)
async def delete_entry(
    entry_id: str,
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.entry_service.delete_entry(room["id"], player, entry_id)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])


@router.delete("", response_model=RoomSnapshot, response_model_by_alias=True)
async def clear_entries(
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomSnapshot:
    room, player = member
    container.entry_service.clear_all_entries(room["id"], player)
    await container.realtime_service.broadcast_room(room["id"])
    return container.room_service.build_snapshot(room["id"], player["id"])
