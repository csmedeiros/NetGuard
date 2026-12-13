import asyncio
import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Final

import pytest
from fastapi import HTTPException
from prisma.errors import PrismaError

import litellm
from litellm.caching.dual_cache import DualCache
from litellm.proxy._types import UserAPIKeyAuth
from litellm.proxy.guardrails.dlp_event_log import DLPEvent, DLPEventLog
from litellm.proxy.guardrails.guardrail_hooks.litellm_content_filter.content_filter import ContentFilterGuardrail
from litellm.proxy.utils import ProxyLogging
from litellm.types.guardrails import BlockedWord, ContentFilterAction, ContentFilterPattern

CPF: Final = "123.456.789-09"
FORBIDDEN_WORD: Final = "synthetic-forbidden-word"


class RecordingTable:
    def __init__(self) -> None:
        self.rows: list[Mapping[str, object]] = []

    async def create_many(self, data: Sequence[Mapping[str, object]]) -> int:
        self.rows.extend(data)
        return len(data)


def event(request_id: str) -> DLPEvent:
    return DLPEvent(
        request_id=request_id,
        start_time=datetime.now(timezone.utc),
        api_key="",
        team_id=None,
        guardrail_name="dlp",
        action="route",
        matched_rules=("br_cpf",),
        model_group="main-model",
        routed_model_group="on-prem",
        masked_messages="[]",
    )


def _content_filter(
    cpf_action: ContentFilterAction, event_hook: str = "pre_call", run_in_parallel: bool = False
) -> ContentFilterGuardrail:
    return ContentFilterGuardrail(
        guardrail_name="dlp",
        patterns=[ContentFilterPattern(pattern_type="prebuilt", pattern_name="br_cpf", action=cpf_action)],
        blocked_words=[BlockedWord(keyword=FORBIDDEN_WORD, action=ContentFilterAction.BLOCK)],
        on_sensitive_data="route",
        sensitive_data_route_to_model="on-prem",
        event_hook=event_hook,
        run_in_parallel=run_in_parallel,
        default_on=True,
    )


async def _send(guardrail: ContentFilterGuardrail, prompt: str, monkeypatch: pytest.MonkeyPatch) -> RecordingTable:
    table: Final = RecordingTable()
    monkeypatch.setattr(litellm, "callbacks", [guardrail])
    proxy_logging: Final = ProxyLogging(user_api_key_cache=DualCache(), dlp_event_log=DLPEventLog(lambda: table))
    user: Final = UserAPIKeyAuth(api_key="hashed-key", team_id="team-a")
    data: Final = {"model": "main-model", "litellm_call_id": "req-1", "messages": [{"role": "user", "content": prompt}]}
    try:
        if guardrail.event_hook == "during_call":
            await proxy_logging.during_call_hook(data=data, user_api_key_dict=user, call_type="completion")
        else:
            await proxy_logging.pre_call_hook(user_api_key_dict=user, data=data, call_type="completion")
    except HTTPException:
        pass
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    return table


@pytest.mark.asyncio
async def test_a_rerouted_request_writes_one_masked_route_event(monkeypatch: pytest.MonkeyPatch) -> None:
    table: Final = await _send(_content_filter(ContentFilterAction.ROUTE), f"my cpf is {CPF}", monkeypatch)

    assert len(table.rows) == 1
    row: Final = table.rows[0]
    assert (row["request_id"], row["action"], row["matched_rules"]) == ("req-1", "route", ["br_cpf"])
    assert (row["team_id"], row["api_key"]) == ("team-a", "hashed-key")
    assert (row["model_group"], row["routed_model_group"]) == ("main-model", "on-prem")
    assert CPF not in json.dumps(row, default=str)
    assert json.loads(str(row["masked_messages"]))[0]["content"].startswith("my cpf is ")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cpf_action", "event_hook", "run_in_parallel"),
    [
        (ContentFilterAction.ROUTE, "pre_call", False),
        (ContentFilterAction.ROUTE, "pre_call", True),
        (ContentFilterAction.MASK, "during_call", False),
    ],
)
async def test_a_blocked_request_writes_one_masked_block_event(
    monkeypatch: pytest.MonkeyPatch, cpf_action: ContentFilterAction, event_hook: str, run_in_parallel: bool
) -> None:
    table: Final = await _send(
        _content_filter(cpf_action, event_hook, run_in_parallel),
        f"{FORBIDDEN_WORD} and cpf {CPF}",
        monkeypatch,
    )

    assert len(table.rows) == 1
    row: Final = table.rows[0]
    assert (row["action"], row["matched_rules"], row["routed_model_group"]) == ("block", [FORBIDDEN_WORD], None)
    assert CPF not in json.dumps(row, default=str)
    assert FORBIDDEN_WORD not in str(row["masked_messages"])


@pytest.mark.asyncio
async def test_a_clean_request_writes_no_event(monkeypatch: pytest.MonkeyPatch) -> None:
    table: Final = await _send(_content_filter(ContentFilterAction.ROUTE), "hello there", monkeypatch)

    assert table.rows == []


def test_storage_masking_covers_rules_whose_action_does_not_mask() -> None:
    masked: Final = _content_filter(ContentFilterAction.BLOCK).masked_for_storage(
        f"cpf {CPF} and {FORBIDDEN_WORD.upper()}"
    )

    assert CPF not in masked
    assert FORBIDDEN_WORD not in masked.lower()
    assert masked.startswith("cpf ")


@pytest.mark.asyncio
async def test_a_failing_write_does_not_stop_later_batches() -> None:
    class FlakyTable(RecordingTable):
        async def create_many(self, data: Sequence[Mapping[str, object]]) -> int:
            if not self.rows and data[0]["request_id"] == "first":
                self.rows.append({"request_id": "failed"})
                raise PrismaError("db down")
            return await super().create_many(data)

    table: Final = FlakyTable()
    log: Final = DLPEventLog(lambda: table)
    log.record(event("first"))
    await asyncio.sleep(0)
    log.record(event("second"))
    await asyncio.sleep(0)
    await asyncio.sleep(0)

    assert [row["request_id"] for row in table.rows] == ["failed", "second"]

