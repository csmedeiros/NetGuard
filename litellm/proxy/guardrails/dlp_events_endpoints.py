"""Read API over LiteLLM_DLPEventLogs for the DLP dashboard, scoped to the caller's teams."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Annotated, Final, Literal, TypeAlias

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, JsonValue

from litellm.proxy._types import LitellmUserRoles, UserAPIKeyAuth
from litellm.proxy.auth.user_api_key_auth import user_api_key_auth

if TYPE_CHECKING:
    from prisma import models as prisma_models

    from litellm.repositories.prisma_protocols import TableActions

router: Final = APIRouter()

DLP_MAX_RANGE_DAYS: Final = 31
DLP_DEFAULT_RANGE_DAYS: Final = 7
DLP_MAX_PAGE_SIZE: Final = 100
_ALL_TEAMS_ROLES: Final = frozenset({LitellmUserRoles.PROXY_ADMIN, LitellmUserRoles.PROXY_ADMIN_VIEW_ONLY})


@dataclass(frozen=True, slots=True)
class DLPWindow:
    start: datetime
    end_exclusive: datetime


@dataclass(frozen=True, slots=True)
class AllTeams:
    pass


@dataclass(frozen=True, slots=True)
class Teams:
    ids: frozenset[str]


TeamScope: TypeAlias = AllTeams | Teams


@dataclass(frozen=True, slots=True)
class BadRequest:
    detail: str


@dataclass(frozen=True, slots=True)
class Forbidden:
    detail: str


DLPQueryError: TypeAlias = BadRequest | Forbidden


class DLPEventRow(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: str
    start_time: str
    team_id: str | None
    api_key: str
    action: str
    matched_rules: tuple[str, ...]
    model_group: str
    routed_model_group: str | None
    masked_messages: JsonValue


class DLPEventsResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    events: tuple[DLPEventRow, ...]
    total: int
    page: int
    page_size: int


def resolve_window(start_date: str | None, end_date: str | None, today: date) -> DLPWindow | BadRequest:
    try:
        end: Final = date.fromisoformat(end_date) if end_date else today
        start: Final = (
            date.fromisoformat(start_date) if start_date else end - timedelta(days=DLP_DEFAULT_RANGE_DAYS - 1)
        )
    except ValueError:
        return BadRequest("start_date and end_date must be in YYYY-MM-DD format")
    if end < start:
        return BadRequest("start_date must be on or before end_date")
    if (end - start).days + 1 > DLP_MAX_RANGE_DAYS:
        return BadRequest(f"date range must be at most {DLP_MAX_RANGE_DAYS} days")
    return DLPWindow(
        start=datetime.combine(start, time.min, tzinfo=timezone.utc),
        end_exclusive=datetime.combine(end + timedelta(days=1), time.min, tzinfo=timezone.utc),
    )


def resolve_team_filter(scope: TeamScope, team_id: str | None) -> Mapping[str, object] | Forbidden:
    match scope:
        case AllTeams():
            return {} if team_id is None else {"team_id": team_id}
        case Teams(ids=ids):
            if team_id is None:
                return {"team_id": {"in": sorted(ids)}}
            if team_id in ids:
                return {"team_id": team_id}
            return Forbidden("team_id is outside the teams this key can read")


def events_where(
    window: DLPWindow,
    team_filter: Mapping[str, object],
    action: Literal["route", "block"] | None,
    rule: str | None,
) -> Mapping[str, object]:
    return {
        "startTime": {"gte": window.start, "lt": window.end_exclusive},
        **team_filter,
        **({} if action is None else {"action": action}),
        **({} if rule is None else {"matched_rules": {"has": rule}}),
    }


def _row(event: prisma_models.LiteLLM_DLPEventLogs) -> DLPEventRow:
    return DLPEventRow(
        id=event.id,
        start_time=event.startTime.astimezone(timezone.utc).isoformat(),
        team_id=event.team_id,
        api_key=event.api_key,
        action=event.action,
        matched_rules=tuple(event.matched_rules),
        model_group=event.model_group,
        routed_model_group=event.routed_model_group,
        masked_messages=event.masked_messages,
    )


async def list_dlp_events(
    table: TableActions[prisma_models.LiteLLM_DLPEventLogs],
    where: Mapping[str, object],
    page: int,
    page_size: int,
) -> DLPEventsResponse:
    rows: Final[Sequence[prisma_models.LiteLLM_DLPEventLogs]] = await table.find_many(
        where=where,
        order=[{"startTime": "desc"}, {"id": "desc"}],
        skip=(page - 1) * page_size,
        take=page_size,
    )
    total: Final = await table.count(where=where)
    return DLPEventsResponse(events=tuple(_row(r) for r in rows), total=total, page=page, page_size=page_size)


async def caller_team_scope(
    auth: UserAPIKeyAuth, member_teams: Callable[[UserAPIKeyAuth], Awaitable[Sequence[str]]]
) -> TeamScope:
    if auth.user_role in _ALL_TEAMS_ROLES:
        return AllTeams()
    key_team: Final = (auth.team_id,) if auth.team_id else ()
    return Teams(frozenset((*key_team, *(await member_teams(auth)))))


def raise_public(error: DLPQueryError) -> HTTPException:
    match error:
        case BadRequest(detail=detail):
            return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
        case Forbidden(detail=detail):
            return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


@router.get(
    "/dlp/events",
    tags=["Guardrails"],
    dependencies=[Depends(user_api_key_auth)],
    response_model=DLPEventsResponse,
)
async def dlp_events(
    user_api_key_dict: Annotated[UserAPIKeyAuth, Depends(user_api_key_auth)],
    start_date: Annotated[str | None, Query(description="YYYY-MM-DD, UTC")] = None,
    end_date: Annotated[str | None, Query(description="YYYY-MM-DD, UTC, inclusive")] = None,
    team_id: str | None = None,
    action: Literal["route", "block"] | None = None,
    rule: str | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=DLP_MAX_PAGE_SIZE)] = 50,
) -> DLPEventsResponse:
    """List masked DLP events, newest first. The original prompt is never stored, so it is never returned."""
    from litellm.proxy.guardrails.guardrail_endpoints import get_user_team_ids
    from litellm.proxy.proxy_server import prisma_client
    from litellm.repositories.table_repositories import DLPEventLogsRepository

    window: Final = resolve_window(start_date, end_date, datetime.now(timezone.utc).date())
    if isinstance(window, BadRequest):
        raise raise_public(window)
    team_filter: Final = resolve_team_filter(await caller_team_scope(user_api_key_dict, get_user_team_ids), team_id)
    if isinstance(team_filter, Forbidden):
        raise raise_public(team_filter)
    if prisma_client is None:
        return DLPEventsResponse(events=(), total=0, page=page, page_size=page_size)
    return await list_dlp_events(
        DLPEventLogsRepository(prisma_client).table,
        events_where(window, team_filter, action, rule),
        page,
        page_size,
    )
