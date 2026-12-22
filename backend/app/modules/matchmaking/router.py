import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from redis import Redis
from sqlalchemy.orm import Session

from app.cache.redis import get_sync_redis
from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.discovery.service import DiscoveryService
from app.modules.matchmaking import cache
from app.modules.matchmaking.schemas import (
    FeedbackWrite,
    MatchCard,
    MatchPage,
    MatchScoreRead,
    MatchSettingsRead,
    MatchSettingsUpdate,
)
from app.modules.matchmaking.service import MatchService
from app.modules.users.models import RoleName

# Changes to a member's matching details mark their recommendations stale.
cache.install(get_sync_redis)

Db = Annotated[Session, Depends(get_db)]
Cache = Annotated[Redis, Depends(get_sync_redis)]

router = APIRouter(dependencies=[Depends(require_roles(RoleName.MEMBER))])


@router.get("/recommended", response_model=ApiResponse[list[MatchCard]])
def recommended(
    query: Annotated[MatchPage, Query()], user: CurrentUser, db: Db, redis: Cache
) -> dict:
    """The member's matches, best first. Rebuilt when stale or after their details change."""
    service = MatchService(db, redis)
    items, total = service.recommended(user, query.page, query.page_size, query.only_new)
    service.discovery.prepare_cards(user, [profile for profile, _ in items])
    return success_response(
        [service.to_card(user, profile, row) for profile, row in items],
        meta={
            "page": query.page,
            "page_size": DiscoveryService.page_size(query.page_size),
            "total": total,
        },
    )


@router.get("/daily", response_model=ApiResponse[list[MatchCard]])
def daily(user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Today's handful of matches, chosen once a day, avoiding recent repeats."""
    service = MatchService(db, redis)
    items, day = service.daily(user)
    service.discovery.prepare_cards(user, [profile for profile, _ in items])
    return success_response(
        [service.to_card(user, profile, row) for profile, row in items],
        meta={"day": day.isoformat(), "total": len(items)},
    )


@router.get("/preferences", response_model=ApiResponse[MatchSettingsRead])
def read_settings(user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Which partner preferences are must-haves."""
    return success_response(MatchSettingsRead(must_have=MatchService(db, redis).must_have(user)))


@router.patch("/preferences", response_model=ApiResponse[MatchSettingsRead])
def update_settings(data: MatchSettingsUpdate, user: CurrentUser, db: Db, redis: Cache) -> dict:
    must_have = MatchService(db, redis).set_must_have(user, data.must_have)
    return success_response(MatchSettingsRead(must_have=must_have))


@router.post("/feedback", response_model=ApiResponse[None])
def feedback(data: FeedbackWrite, user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Mark a profile a good match or not interesting; `clear` takes it back."""
    MatchService(db, redis).give_feedback(user, data.profile_id, data.action)
    return success_response(None)


@router.get("/{profile_id}/score", response_model=ApiResponse[MatchScoreRead])
def score(profile_id: uuid.UUID, user: CurrentUser, db: Db, redis: Cache) -> dict:
    """Compatibility with one visible profile, factor by factor."""
    return success_response(MatchService(db, redis).score(user, profile_id))
