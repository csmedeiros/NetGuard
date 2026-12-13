import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Final

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from litellm.proxy._types import LitellmUserRoles, UserAPIKeyAuth
from litellm.proxy.guardrails.dlp_events_endpoints import (
    AllTeams,
    BadRequest,
    DLPWindow,
    Forbidden,
    Teams,
    caller_team_scope,
    events_where,
    list_dlp_events,
    as_http_error,
    resolve_team_filter,
    resolve_window,
    resolve_zone,
    dlp_overview,
    previous_window,
)

NOW: Final = datetime(2026, 12, 13, 15, tzinfo=timezone.utc)
UTC: Final = ZoneInfo("UTC")
SAO_PAULO: Final = ZoneInfo("America/Sao_Paulo")


@dataclass(frozen=True, slots=True)
class FakeEvent:
    id: str
    startTime: datetime
    team_id: str | None
    action: str = "route"
    api_key: str = "hashed"
    matched_rules: tuple[str, ...] = ("cpf",)
    model_group: str = "gpt"
    routed_model_group: str | None = "local"
    masked_messages: list[dict[str, str]] = field(  # mutable-ok: mirrors the Json list prisma returns
        default_factory=lambda: [{"role": "user", "content": "cpf [CPF_REDACTED]"}]
    )


@dataclass(frozen=True, slots=True)
class FakeTable:
    rows: tuple[FakeEvent, ...]
    calls: list[Mapping[str, object]] = field(default_factory=list)  # mutable-ok: records calls for assertions

    def _matches(self, row: FakeEvent, where: Mapping[str, object]) -> bool:
        window = where["startTime"]
        assert isinstance(window, dict)
        team = where.get("team_id")
        in_team = team is None or (isinstance(team, dict) and row.team_id in team["in"])
        rule = where.get("matched_rules")
        has_rule = rule is None or (isinstance(rule, dict) and rule["has"] in row.matched_rules)
        return (
            window["gte"] <= row.startTime < window["lt"]
            and in_team
            and where.get("action", row.action) == row.action
            and has_rule
        )

    async def find_many(
        self, *, where: Mapping[str, object], order: object, skip: int, take: int
    ) -> Sequence[FakeEvent]:
        self.calls.append({"order": order})
        hits = sorted(
            (r for r in self.rows if self._matches(r, where)), key=lambda r: (r.startTime, r.id), reverse=True
        )
        return hits[skip : skip + take]

    async def count(self, *, where: Mapping[str, object]) -> int:
        return sum(1 for r in self.rows if self._matches(r, where))


def _at(day: int, hour: int = 12) -> datetime:
    return datetime(2026, 12, day, hour, tzinfo=timezone.utc)


def test_window_defaults_to_the_last_seven_days_ending_today_inclusive() -> None:
    window = resolve_window(None, None, UTC, NOW)
    assert window == DLPWindow(start=_at(7, 0), end_exclusive=_at(14, 0))


@pytest.mark.parametrize(
    ("start", "end"),
    [("2026-11-01", "2026-12-02"), ("2026-12-10", "2026-12-09"), ("12/01/2026", None), ("2026-12-01", "tomorrow")],
)
def test_window_rejects_bad_dates_and_ranges_over_31_days(start: str, end: str | None) -> None:
    assert isinstance(resolve_window(start, end, UTC, NOW), BadRequest)


def test_window_accepts_exactly_31_days() -> None:
    assert isinstance(resolve_window("2026-11-02", "2026-12-02", UTC, NOW), DLPWindow)


def test_window_dates_are_local_days_in_the_requested_zone() -> None:
    window = resolve_window("2026-12-10", "2026-12-10", SAO_PAULO, NOW)
    assert window == DLPWindow(start=_at(10, 3), end_exclusive=_at(11, 3))


def test_default_window_ends_on_the_local_today_not_the_utc_one() -> None:
    late_evening_in_sao_paulo = datetime(2026, 12, 14, 1, tzinfo=timezone.utc)
    window = resolve_window(None, None, SAO_PAULO, late_evening_in_sao_paulo)
    assert isinstance(window, DLPWindow)
    assert window.end_exclusive == _at(14, 3)


def test_unknown_zone_is_a_bad_request() -> None:
    assert isinstance(resolve_zone("Mars/Olympus"), BadRequest)
    assert resolve_zone("America/Sao_Paulo") == SAO_PAULO


def test_admin_scope_reads_every_team_or_one_chosen_team() -> None:
    assert resolve_team_filter(AllTeams(), None) is None
    assert resolve_team_filter(AllTeams(), "t9") == ("t9",)


def test_member_scope_is_limited_to_their_teams_and_forbidden_elsewhere() -> None:
    scope = Teams(frozenset({"t1", "t2"}))
    assert resolve_team_filter(scope, None) == ("t1", "t2")
    assert resolve_team_filter(scope, "t2") == ("t2",)
    assert isinstance(resolve_team_filter(scope, "t3"), Forbidden)


async def _member_teams(_: UserAPIKeyAuth) -> Sequence[str]:
    return ("t2",)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", [LitellmUserRoles.PROXY_ADMIN, LitellmUserRoles.PROXY_ADMIN_VIEW_ONLY])
async def test_admin_roles_see_all_teams(role: LitellmUserRoles) -> None:
    assert await caller_team_scope(UserAPIKeyAuth(user_role=role), _member_teams) == AllTeams()


@pytest.mark.asyncio
async def test_other_users_see_the_key_team_and_their_member_teams() -> None:
    auth = UserAPIKeyAuth(user_role=LitellmUserRoles.INTERNAL_USER, team_id="t1", user_id="u")
    assert await caller_team_scope(auth, _member_teams) == Teams(frozenset({"t1", "t2"}))


@pytest.mark.asyncio
async def test_list_filters_by_window_team_action_and_rule_newest_first() -> None:
    table = FakeTable(
        rows=(
            FakeEvent("a", _at(8), "t1"),
            FakeEvent("b", _at(9), "t1", action="block"),
            FakeEvent("c", _at(10), "t2"),
            FakeEvent("d", _at(11), "t1", matched_rules=("email",)),
            FakeEvent("e", _at(1), "t1"),
        )
    )
    window = resolve_window("2026-12-07", "2026-12-13", UTC, NOW)
    assert isinstance(window, DLPWindow)

    everything = await list_dlp_events(table, events_where(window, ("t1",), None, None), 1, 50)
    routed_cpf = await list_dlp_events(table, events_where(window, ("t1",), "route", "cpf"), 1, 50)

    assert [e.id for e in everything.events] == ["d", "b", "a"]
    assert everything.total == 3
    assert [e.id for e in routed_cpf.events] == ["a"]
    assert routed_cpf.events[0].start_time == "2026-12-08T12:00:00+00:00"
    assert routed_cpf.events[0].masked_messages == [{"role": "user", "content": "cpf [CPF_REDACTED]"}]


@pytest.mark.asyncio
async def test_pages_split_results_while_total_counts_all_matches() -> None:
    table = FakeTable(rows=tuple(FakeEvent(f"e{i}", _at(8, i), "t1") for i in range(5)))
    window = resolve_window(None, None, UTC, NOW)
    assert isinstance(window, DLPWindow)
    where = events_where(window, None, None, None)

    first, last = await list_dlp_events(table, where, 1, 2), await list_dlp_events(table, where, 3, 2)

    assert [e.id for e in first.events] == ["e4", "e3"]
    assert [e.id for e in last.events] == ["e0"]
    assert (first.total, last.total, last.page) == (5, 5, 3)


def test_errors_map_to_400_and_403() -> None:
    bad, forbidden = as_http_error(BadRequest("x")), as_http_error(Forbidden("y"))
    assert isinstance(bad, HTTPException) and bad.status_code == 400
    assert forbidden.status_code == 403


def test_route_rejects_page_size_over_100_and_non_member_team() -> None:
    from litellm.proxy.auth.user_api_key_auth import user_api_key_auth
    from litellm.proxy.proxy_server import app

    app.dependency_overrides[user_api_key_auth] = lambda: UserAPIKeyAuth(
        user_role=LitellmUserRoles.INTERNAL_USER, team_id="t1"
    )
    try:
        client = TestClient(app)
        assert client.get("/dlp/events", params={"page_size": 101}).status_code == 422
        assert client.get("/dlp/events", params={"team_id": "t9"}).status_code == 403
        assert client.get("/dlp/events", params={"team_id": ""}).status_code == 200
        assert client.get("/dlp/events/overview", params={"team_id": "t9"}).status_code == 403
        assert client.get("/dlp/events/overview", params={"tz": "Mars/Olympus"}).status_code == 400
        assert (
            client.get("/dlp/events", params={"start_date": "2026-01-01", "end_date": "2026-03-01"}).status_code == 400
        )
    finally:
        app.dependency_overrides.clear()


@dataclass(frozen=True, slots=True)
class FakeDb:
    calls: list[tuple[str, tuple[object, ...]]] = field(default_factory=list)  # mutable-ok: records calls

    async def query_raw(self, query: str, *args: object) -> Sequence[Mapping[str, object]]:
        self.calls.append((query, args))
        if "width_bucket" in query:
            return (
                {"bucket": 1, "action": "block", "count": 2},
                {"bucket": 6, "action": "route", "count": 4},
                {"bucket": 7, "action": "route", "count": 2},
            )
        if "GROUP BY team_id" in query:
            return ({"key": "t1", "count": 8},)
        if "unnest" in query:
            return ({"key": "br_cpf", "count": 5}, {"key": "email", "count": 4})
        if "routed_model_group" in query:
            return ({"key": "local", "count": 6},)
        return ({"key": None, "count": 3},)


@pytest.mark.asyncio
async def test_overview_derives_total_and_share_and_queries_the_previous_window_of_equal_length() -> None:
    db = FakeDb()
    window = DLPWindow(start=_at(7, 3), end_exclusive=_at(14, 3))

    overview = await dlp_overview(db, window, ("t1",), SAO_PAULO)

    assert (overview.total, overview.protected_share, overview.previous_total) == (8, 1.0, 3)
    assert overview.totals == {"route": 6, "block": 2}
    assert [r.key for r in overview.by_rule] == ["br_cpf", "email"]
    previous_args = next(args for q, args in db.calls if "SELECT NULL" in q)
    assert previous_args == ("2026-11-30T03:00:00", "2026-12-07T03:00:00", '["t1"]')
    assert [(p.day, p.action, p.count) for p in overview.trend] == [
        ("2026-12-07", "block", 2),
        ("2026-12-12", "route", 4),
        ("2026-12-13", "route", 2),
    ]


@pytest.mark.asyncio
async def test_trend_buckets_start_at_each_local_midnight_across_a_dst_change() -> None:
    db = FakeDb()
    new_york = ZoneInfo("America/New_York")
    window = resolve_window("2027-03-13", "2027-03-19", new_york, NOW)
    assert isinstance(window, DLPWindow)

    await dlp_overview(db, window, None, new_york)

    trend_args = next(args for q, args in db.calls if "width_bucket" in q)
    assert trend_args[:2] == ("2027-03-13T05:00:00", "2027-03-20T04:00:00")
    assert json.loads(str(trend_args[3]))[:3] == ["2027-03-13T05:00:00", "2027-03-14T05:00:00", "2027-03-15T04:00:00"]


@pytest.mark.asyncio
async def test_overview_for_all_teams_sends_no_team_list() -> None:
    db = FakeDb()
    await dlp_overview(db, DLPWindow(start=_at(7, 0), end_exclusive=_at(14, 0)), None, UTC)
    assert all(args[2] is None for _, args in db.calls)


def test_previous_window_keeps_local_midnight_across_a_dst_change() -> None:
    new_york = ZoneInfo("America/New_York")
    window = resolve_window("2027-03-15", "2027-03-21", new_york, NOW)
    assert isinstance(window, DLPWindow)

    previous = previous_window(window, new_york)

    assert previous.start.astimezone(new_york) == datetime(2027, 3, 8, tzinfo=new_york)
    assert previous.end_exclusive == window.start
