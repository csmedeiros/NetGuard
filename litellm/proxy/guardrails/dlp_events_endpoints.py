"""Read API over LiteLLM_DLPEventLogs for the DLP dashboard, scoped to the caller's teams."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Annotated, Final, Literal, Protocol, TypeAlias
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter
from typing_extensions import LiteralString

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
TeamFilter: TypeAlias = tuple[str, ...] | None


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


class DLPCount(BaseModel):
    model_config = ConfigDict(frozen=True)
    key: str | None
    count: int


class DLPTrendPoint(BaseModel):
    model_config = ConfigDict(frozen=True)
    day: str
    action: str
    count: int


class DLPOverviewResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    totals: Mapping[str, int]
    total: int
    protected_share: float
    previous_total: int
    trend: tuple[DLPTrendPoint, ...]
    by_team: tuple[DLPCount, ...]
    by_rule: tuple[DLPCount, ...]
    by_destination: tuple[DLPCount, ...]


class RawQueries(Protocol):
    async def query_raw(self, query: LiteralString, *args: object) -> Sequence[Mapping[str, object]]: ...


_COUNTS: Final = TypeAdapter(tuple[DLPCount, ...])
_FROM: Final = """ FROM "LiteLLM_DLPEventLogs" WHERE "startTime" >= $1::timestamp AND "startTime" < $2::timestamp
    AND ($3::jsonb IS NULL OR team_id IN (SELECT jsonb_array_elements_text($3::jsonb))) """
_TOTAL: Final = f"SELECT NULL AS key, count(*)::int AS count{_FROM}"
_BY_TEAM: Final = f"SELECT team_id AS key, count(*)::int AS count{_FROM}GROUP BY team_id ORDER BY count DESC, key"
_BY_DESTINATION: Final = (
    f"SELECT routed_model_group AS key, count(*)::int AS count{_FROM}"
    "AND action = 'route' GROUP BY routed_model_group ORDER BY count DESC, key"
)
_BY_RULE: Final = (
    f"SELECT rule AS key, count(*)::int AS count FROM (SELECT unnest(matched_rules) AS rule{_FROM}"
    ") rules GROUP BY rule ORDER BY count DESC, key"
)
_TREND_SQL: Final = (
    'SELECT width_bucket("startTime", (SELECT array_agg(b::timestamp ORDER BY i)'
    " FROM jsonb_array_elements_text($4::jsonb) WITH ORDINALITY AS t(b, i))) AS bucket, action,"
    f" count(*)::int AS count{_FROM}GROUP BY 1, 2 ORDER BY 1, 2"
)


class _TrendBucket(BaseModel):
    model_config = ConfigDict(frozen=True)
    bucket: int
    action: str
    count: int


_BUCKETS: Final = TypeAdapter(tuple[_TrendBucket, ...])


def _local_midnight(day: date, zone: ZoneInfo) -> datetime:
    return datetime.combine(day, time.min, tzinfo=zone).astimezone(timezone.utc)


def previous_window(window: DLPWindow, zone: ZoneInfo) -> DLPWindow:
    first_day: Final = window.start.astimezone(zone).date()
    days: Final = (window.end_exclusive.astimezone(zone).date() - first_day).days
    return DLPWindow(start=_local_midnight(first_day - timedelta(days=days), zone), end_exclusive=window.start)


def _naive_utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).replace(tzinfo=None).isoformat()


def _local_days(window: DLPWindow, zone: ZoneInfo) -> tuple[date, ...]:
    first_day: Final = window.start.astimezone(zone).date()
    count: Final = (window.end_exclusive.astimezone(zone).date() - first_day).days
    return tuple(first_day + timedelta(days=offset) for offset in range(count))


async def dlp_overview(
    db: RawQueries, window: DLPWindow, team_filter: TeamFilter, zone: ZoneInfo
) -> DLPOverviewResponse:
    teams: Final = None if team_filter is None else json.dumps(list(team_filter))
    previous: Final = previous_window(window, zone)
    args: Final = (_naive_utc(window.start), _naive_utc(window.end_exclusive), teams)
    days: Final = _local_days(window, zone)
    day_starts: Final = json.dumps([_naive_utc(_local_midnight(day, zone)) for day in days])
    prev, buckets, by_team, by_rule, by_destination = await asyncio.gather(
        db.query_raw(_TOTAL, _naive_utc(previous.start), _naive_utc(previous.end_exclusive), teams),
        db.query_raw(_TREND_SQL, *args, day_starts),
        db.query_raw(_BY_TEAM, *args),
        db.query_raw(_BY_RULE, *args),
        db.query_raw(_BY_DESTINATION, *args),
    )
    trend: Final = tuple(
        DLPTrendPoint(day=days[row.bucket - 1].isoformat(), action=row.action, count=row.count)
        for row in _BUCKETS.validate_python(buckets)
    )
    actions: Final = frozenset(point.action for point in trend)
    totals: Final = {action: sum(p.count for p in trend if p.action == action) for action in sorted(actions)}
    total: Final = sum(totals.values())
    protected: Final = totals.get("route", 0) + totals.get("block", 0)
    return DLPOverviewResponse(
        totals=totals,
        total=total,
        protected_share=protected / total if total else 0.0,
        previous_total=sum(c.count for c in _COUNTS.validate_python(prev)),
        trend=trend,
        by_team=_COUNTS.validate_python(by_team),
        by_rule=_COUNTS.validate_python(by_rule),
        by_destination=_COUNTS.validate_python(by_destination),
    )


def resolve_zone(tz: str) -> ZoneInfo | BadRequest:
    try:
        return ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        return BadRequest(f"unknown time zone {tz!r}")


def resolve_window(
    start_date: str | None, end_date: str | None, zone: ZoneInfo, now: datetime
) -> DLPWindow | BadRequest:
    try:
        end: Final = date.fromisoformat(end_date) if end_date else now.astimezone(zone).date()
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
        start=_local_midnight(start, zone),
        end_exclusive=_local_midnight(end + timedelta(days=1), zone),
    )


def resolve_team_filter(scope: TeamScope, team_id: str | None) -> TeamFilter | Forbidden:
    """`None` reads every team. A tuple restricts the read to those team ids."""
    match scope:
        case AllTeams():
            return None if team_id is None else (team_id,)
        case Teams(ids=ids):
            if team_id is None:
                return tuple(sorted(ids))
            if team_id in ids:
                return (team_id,)
            return Forbidden("team_id is outside the teams this key can read")


def events_where(
    window: DLPWindow,
    team_filter: TeamFilter,
    action: Literal["route", "block"] | None,
    rule: str | None,
) -> Mapping[str, object]:
    return {
        "startTime": {"gte": window.start, "lt": window.end_exclusive},
        **(
            {}
            if team_filter is None
            else {"team_id": {"in": list(team_filter)}}  # bounded-ok: the caller's own team memberships
        ),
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


async def resolve_query(
    auth: UserAPIKeyAuth,
    member_teams: Callable[[UserAPIKeyAuth], Awaitable[Sequence[str]]],
    start_date: str | None,
    end_date: str | None,
    tz: str,
    team_id: str | None,
) -> tuple[DLPWindow, TeamFilter, ZoneInfo] | DLPQueryError:
    zone: Final = resolve_zone(tz)
    if isinstance(zone, BadRequest):
        return zone
    window: Final = resolve_window(start_date, end_date, zone, datetime.now(timezone.utc))
    if isinstance(window, BadRequest):
        return window
    team_filter: Final = resolve_team_filter(await caller_team_scope(auth, member_teams), team_id or None)
    if isinstance(team_filter, Forbidden):
        return team_filter
    return window, team_filter, zone


def as_http_error(error: DLPQueryError) -> HTTPException:
    match error:
        case BadRequest(detail=detail):
            return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
        case Forbidden(detail=detail):
            return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


@router.get(
    "/dlp/events",
    tags=["Guardrails"],
    response_model=DLPEventsResponse,
)
async def dlp_events(
    user_api_key_dict: Annotated[UserAPIKeyAuth, Depends(user_api_key_auth)],
    start_date: Annotated[str | None, Query(description="YYYY-MM-DD in tz")] = None,
    end_date: Annotated[str | None, Query(description="YYYY-MM-DD in tz, inclusive")] = None,
    team_id: str | None = None,
    tz: Annotated[str, Query(description="IANA time zone of the dates")] = "UTC",
    action: Literal["route", "block"] | None = None,
    rule: str | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=DLP_MAX_PAGE_SIZE)] = 50,
) -> DLPEventsResponse:
    """List masked DLP events, newest first. The original prompt is never stored, so it is never returned."""
    from litellm.proxy.guardrails.guardrail_endpoints import get_user_team_ids
    from litellm.proxy.proxy_server import prisma_client
    from litellm.repositories.table_repositories import DLPEventLogsRepository

    query: Final = await resolve_query(user_api_key_dict, get_user_team_ids, start_date, end_date, tz, team_id)
    if isinstance(query, BadRequest | Forbidden):
        raise as_http_error(query)
    window, team_filter, _ = query
    if prisma_client is None:
        return DLPEventsResponse(events=(), total=0, page=page, page_size=page_size)
    return await list_dlp_events(
        DLPEventLogsRepository(prisma_client).table,
        events_where(window, team_filter, action, rule),
        page,
        page_size,
    )


@router.get("/dlp/events/overview", tags=["Guardrails"], response_model=DLPOverviewResponse)
async def dlp_events_overview(
    user_api_key_dict: Annotated[UserAPIKeyAuth, Depends(user_api_key_auth)],
    start_date: Annotated[str | None, Query(description="YYYY-MM-DD in tz")] = None,
    end_date: Annotated[str | None, Query(description="YYYY-MM-DD in tz, inclusive")] = None,
    team_id: str | None = None,
    tz: Annotated[str, Query(description="IANA time zone of the dates and of the daily trend")] = "UTC",
) -> DLPOverviewResponse:
    """Totals, trend, and breakdowns of DLP events for the caller's teams."""
    from litellm.proxy.guardrails.guardrail_endpoints import get_user_team_ids
    from litellm.proxy.proxy_server import prisma_client

    query: Final = await resolve_query(user_api_key_dict, get_user_team_ids, start_date, end_date, tz, team_id)
    if isinstance(query, BadRequest | Forbidden):
        raise as_http_error(query)
    window, team_filter, zone = query
    if prisma_client is None:
        return DLPOverviewResponse(
            totals={},
            total=0,
            protected_share=0.0,
            previous_total=0,
            trend=(),
            by_team=(),
            by_rule=(),
            by_destination=(),
        )
    return await dlp_overview(prisma_client.read_db, window, team_filter, zone)
