import json
import os
import re
import secrets
from collections.abc import Iterator, Mapping, Sequence
from datetime import datetime, timezone
from typing import Final
from zoneinfo import ZoneInfo

import psycopg
import pytest
from psycopg.rows import dict_row

from litellm.proxy.guardrails.dlp_events_endpoints import DLPCount, DLPWindow, dlp_overview, resolve_window

pytestmark = pytest.mark.skipif("DATABASE_URL" not in os.environ, reason="needs a live Postgres")

SAO_PAULO: Final = ZoneInfo("America/Sao_Paulo")
_PLACEHOLDER: Final = re.compile(r"\$(\d+)")


class PsycopgRawQueries:
    def __init__(self, connection: psycopg.AsyncConnection[dict[str, object]]) -> None:
        self._connection = connection

    async def query_raw(self, query: str, *args: object) -> Sequence[Mapping[str, object]]:
        named: Final = _PLACEHOLDER.sub(lambda m: f"%(p{m.group(1)})s", query)
        params: Final = {f"p{i}": value for i, value in enumerate(args, start=1)}
        cursor: Final = await self._connection.execute(named, params)
        return await cursor.fetchall()


def _utc(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 12, day, hour, minute)


@pytest.fixture
def seeded() -> Iterator[tuple[str, str]]:
    mine: Final = f"dlp-it-{secrets.token_hex(4)}"
    other: Final = f"dlp-it-{secrets.token_hex(4)}"
    rows: Final = (
        (_utc(10, 2, 30), mine, "route", ["br_cpf", "email"], "local"),
        (_utc(10, 3, 30), mine, "block", ["br_cpf"], None),
        (_utc(11, 12), mine, "route", ["email"], "local"),
        (_utc(11, 13), other, "route", ["email"], "remote"),
        (_utc(7, 12), mine, "route", ["email"], "local"),
    )
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as connection:
        for start, team, action, rules, routed in rows:
            connection.execute(
                'INSERT INTO "LiteLLM_DLPEventLogs" (id, request_id, "startTime", team_id, guardrail_name, action,'
                " matched_rules, routed_model_group) VALUES (%s, %s, %s, %s, 'cf', %s, %s, %s)",
                (secrets.token_hex(8), secrets.token_hex(8), start, team, action, rules, routed),
            )
        yield mine, other
        connection.execute('DELETE FROM "LiteLLM_DLPEventLogs" WHERE team_id IN (%s, %s)', (mine, other))


@pytest.mark.asyncio
async def test_overview_sql_counts_only_member_teams_and_buckets_days_in_the_callers_zone(
    seeded: tuple[str, str],
) -> None:
    mine, other = seeded
    window = resolve_window("2026-12-09", "2026-12-11", SAO_PAULO, datetime.now(timezone.utc))
    assert isinstance(window, DLPWindow)

    async with await psycopg.AsyncConnection.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as connection:
        overview = await dlp_overview(PsycopgRawQueries(connection), window, (mine,), SAO_PAULO)

    assert overview.totals == {"route": 2, "block": 1}
    assert overview.previous_total == 1
    assert overview.by_team == (DLPCount(key=mine, count=3),)
    assert overview.by_rule == (DLPCount(key="br_cpf", count=2), DLPCount(key="email", count=2))
    assert overview.by_destination == (DLPCount(key="local", count=2),)
    assert [(p.day, p.action, p.count) for p in overview.trend] == [
        ("2026-12-09", "route", 1),
        ("2026-12-10", "block", 1),
        ("2026-12-11", "route", 1),
    ]
    assert other not in json.dumps(overview.model_dump(mode="json"))
