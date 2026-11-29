from fastapi import APIRouter, Depends

from times_over.models import RoomStats
from times_over.routes.deps import AppContainer, get_container, require_room_member

router = APIRouter(prefix="/api/rooms/{code}", tags=["stats"])


@router.get("/stats", response_model=RoomStats, response_model_by_alias=True)
async def get_room_stats(
    member=Depends(require_room_member),
    container: AppContainer = Depends(get_container),
) -> RoomStats:
    room, _ = member
    return container.stats_service.get_room_stats(room["id"])
