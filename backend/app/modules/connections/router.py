import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.responses import ApiResponse, success_response
from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser, require_roles
from app.modules.connections.schemas import (
    BlockedItem,
    ConnectionItem,
    ContactRead,
    Direction,
    InterestItem,
    InterestQuery,
    InterestRead,
    InterestUpdate,
    InterestWrite,
    RelationshipRead,
    ReportRead,
    ReportWrite,
    ShortlistItem,
    ShortlistUpdate,
    ShortlistWrite,
)
from app.modules.connections.service import ConnectionService
from app.modules.discovery.schemas import Page
from app.modules.discovery.service import DiscoveryService
from app.modules.users.models import RoleName

Db = Annotated[Session, Depends(get_db)]
members_only = [Depends(require_roles(RoleName.MEMBER))]

interests_router = APIRouter(dependencies=members_only)
connections_router = APIRouter(dependencies=members_only)
shortlist_router = APIRouter(dependencies=members_only)
blocks_router = APIRouter(dependencies=members_only)
reports_router = APIRouter(dependencies=members_only)
# Served under /profiles, next to the profile they describe.
profile_router = APIRouter(dependencies=members_only)


def _page(items, total: int, page: int, page_size: int) -> dict:
    return success_response(
        items,
        meta={"page": page, "page_size": DiscoveryService.page_size(page_size), "total": total},
    )


# --- Interests ---------------------------------------------------------------------------


@interests_router.post("", response_model=ApiResponse[InterestRead])
def send_interest(data: InterestWrite, user: CurrentUser, db: Db) -> dict:
    """Send an interest. Limited per 24 hours; one pending interest between two members."""
    service = ConnectionService(db)
    return success_response(
        service.interest_read(user, service.send_interest(user, data.profile_id))
    )


@interests_router.get("/sent", response_model=ApiResponse[list[InterestItem]])
def sent_interests(query: Annotated[InterestQuery, Query()], user: CurrentUser, db: Db) -> dict:
    items, total = ConnectionService(db).interest_list(
        user, Direction.SENT, query.status, query.page, query.page_size
    )
    return _page(items, total, query.page, query.page_size)


@interests_router.get("/received", response_model=ApiResponse[list[InterestItem]])
def received_interests(query: Annotated[InterestQuery, Query()], user: CurrentUser, db: Db) -> dict:
    items, total = ConnectionService(db).interest_list(
        user, Direction.RECEIVED, query.status, query.page, query.page_size
    )
    return _page(items, total, query.page, query.page_size)


@interests_router.patch("/{interest_id}", response_model=ApiResponse[InterestRead])
def answer_interest(
    interest_id: uuid.UUID, data: InterestUpdate, user: CurrentUser, db: Db
) -> dict:
    """Accept or reject (receiver), or withdraw (sender). Only a pending interest changes."""
    service = ConnectionService(db)
    return success_response(
        service.interest_read(user, service.respond(user, interest_id, data.action))
    )


# --- Connections -------------------------------------------------------------------------


@connections_router.get("", response_model=ApiResponse[list[ConnectionItem]])
def connections(page: Annotated[Page, Query()], user: CurrentUser, db: Db) -> dict:
    """Members who accepted each other's interest, newest first."""
    items, total = ConnectionService(db).connection_list(user, page.page, page.page_size)
    return _page(items, total, page.page, page.page_size)


# --- Shortlist ---------------------------------------------------------------------------


@shortlist_router.get("", response_model=ApiResponse[list[ShortlistItem]])
def shortlist(page: Annotated[Page, Query()], user: CurrentUser, db: Db) -> dict:
    """The member's own shortlist. Nobody else, including the shortlisted member, sees it."""
    items, total = ConnectionService(db).shortlist_list(user, page.page, page.page_size)
    return _page(items, total, page.page, page.page_size)


@shortlist_router.post("", response_model=ApiResponse[None])
def add_to_shortlist(data: ShortlistWrite, user: CurrentUser, db: Db) -> dict:
    """Add a profile; adding it again only updates the note."""
    ConnectionService(db).save_to_shortlist(user, data.profile_id, data.note)
    return success_response(None)


@shortlist_router.patch("/{profile_id}", response_model=ApiResponse[None])
def update_shortlist(
    profile_id: uuid.UUID, data: ShortlistUpdate, user: CurrentUser, db: Db
) -> dict:
    ConnectionService(db).update_shortlist_note(user, profile_id, data.note)
    return success_response(None)


@shortlist_router.delete("/{profile_id}", response_model=ApiResponse[None])
def remove_from_shortlist(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    ConnectionService(db).remove_from_shortlist(user, profile_id)
    return success_response(None)


# --- Blocks and reports ------------------------------------------------------------------


@blocks_router.get("", response_model=ApiResponse[list[BlockedItem]])
def blocked_members(user: CurrentUser, db: Db) -> dict:
    return success_response(ConnectionService(db).blocked_list(user))


@blocks_router.post("/{profile_id}", response_model=ApiResponse[None])
def block_member(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Block both ways: ends the connection and pending interests, hides both from each
    other everywhere. Blocking again changes nothing."""
    ConnectionService(db).block(user, profile_id)
    return success_response(None)


@blocks_router.delete("/{profile_id}", response_model=ApiResponse[None])
def unblock_member(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Unblock. An ended connection is not restored."""
    ConnectionService(db).unblock(user, profile_id)
    return success_response(None)


@reports_router.post("", response_model=ApiResponse[ReportRead])
def report_member(data: ReportWrite, user: CurrentUser, db: Db) -> dict:
    """Report a profile to the team, optionally blocking the member too."""
    return success_response(
        ReportRead.model_validate(ConnectionService(db).report(user, data), from_attributes=True)
    )


# --- One profile -------------------------------------------------------------------------


@profile_router.get("/{profile_id}/relationship", response_model=ApiResponse[RelationshipRead])
def relationship(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """The member's interest, connection and shortlist state with this profile."""
    return success_response(ConnectionService(db).relationship(user, profile_id))


@profile_router.get("/{profile_id}/contact", response_model=ApiResponse[ContactRead])
def contact(profile_id: uuid.UUID, user: CurrentUser, db: Db) -> dict:
    """Phone and email, when the member shares them with connections and you are one."""
    return success_response(ConnectionService(db).contact(user, profile_id))
