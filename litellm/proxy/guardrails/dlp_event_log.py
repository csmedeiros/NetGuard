"""Masked DLP detection events, written to LiteLLM_DLPEventLogs in batches off the response path."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal, Protocol

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError

from litellm._logging import verbose_proxy_logger
from litellm.constants import SPEND_LOG_WRITE_BATCH_MAX_BYTES, SPEND_LOG_WRITE_BATCH_MAX_ROWS
from litellm.proxy._types import DB_RETRY_SAFE_ERROR_TYPES
from litellm.proxy.db.spend_log_batching import spend_log_write_batches

DLP_EVENT_QUEUE_MAX: Final = 10_000


class DLPEventTable(Protocol):
    async def create_many(self, data: Sequence[Mapping[str, object]]) -> int: ...


class _TextPart(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    type: str
    text: str | None = None


class _Message(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    role: str
    content: str | tuple[_TextPart, ...] | None = None


_MESSAGES: Final = TypeAdapter(tuple[_Message, ...])


def _masked_content(content: str | tuple[_TextPart, ...] | None, mask: Callable[[str], str]) -> str:
    if isinstance(content, str):
        return mask(content)
    if content is None:
        return ""
    return "\n".join(mask(part.text) for part in content if part.text is not None)


def masked_messages_json(messages: object, mask: Callable[[str], str]) -> str:
    """The request messages as a JSON list of {role, content}, with every text run through `mask`.

    Messages that do not parse are stored as an empty list, since storing them unmasked could leak the original.
    """
    try:
        parsed: Final = _MESSAGES.validate_python(messages or ())
    except ValidationError:
        return "[]"
    return json.dumps([{"role": m.role, "content": _masked_content(m.content, mask)} for m in parsed])


class _BlockDetail(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")
    pattern: str | None = None
    category: str | None = None
    keyword: str | None = None


_RULES: Final = TypeAdapter(tuple[str, ...])


def blocked_rules(detail: object) -> tuple[str, ...]:
    try:
        parsed: Final = _BlockDetail.model_validate(detail)
    except ValidationError:
        return ()
    return tuple(rule for rule in (parsed.pattern, parsed.category, parsed.keyword) if rule is not None)


def routed_rules(detection_info: Mapping[str, object]) -> tuple[str, ...]:
    try:
        return _RULES.validate_python(detection_info.get("matched_rules", ()))
    except ValidationError:
        return ()


@dataclass(frozen=True, slots=True)
class DLPEvent:
    request_id: str
    start_time: datetime
    api_key: str
    team_id: str | None
    guardrail_name: str
    action: Literal["route", "block"]
    matched_rules: tuple[str, ...]
    model_group: str
    routed_model_group: str | None
    masked_messages: str

    def row(self) -> Mapping[str, object]:
        return {
            "request_id": self.request_id,
            "startTime": self.start_time,
            "api_key": self.api_key,
            "team_id": self.team_id,
            "guardrail_name": self.guardrail_name,
            "action": self.action,
            "matched_rules": list(self.matched_rules),
            "model_group": self.model_group,
            "routed_model_group": self.routed_model_group,
            "masked_messages": self.masked_messages,
        }


class DLPEventLog:
    """Queues events and drains them with one background task, so recording never awaits the database."""

    def __init__(self, table: Callable[[], DLPEventTable | None]) -> None:
        self._table: Final = table
        self._pending: tuple[DLPEvent, ...] = ()
        self._drain_task: asyncio.Task[None] | None = None

    def record(self, event: DLPEvent) -> None:
        if len(self._pending) >= DLP_EVENT_QUEUE_MAX:
            verbose_proxy_logger.warning("DLP event queue full, dropping event for request %s", event.request_id)
            return
        self._pending = (*self._pending, event)
        if self._drain_task is None or self._drain_task.done():
            self._drain_task = asyncio.create_task(self._drain())

    async def _drain(self) -> None:
        while self._pending:
            batch, self._pending = self._pending, ()
            try:
                await self._write(batch)
            except Exception as e:  # noqa: BLE001  # one bad batch must not stop the drain or drop later events
                verbose_proxy_logger.warning("DLP event batch dropped (non-fatal): %s", type(e).__name__)

    async def _write(self, batch: tuple[DLPEvent, ...]) -> None:
        from prisma.errors import PrismaError

        table: Final = self._table()
        if table is None:
            return
        for rows in spend_log_write_batches(
            tuple(event.row() for event in batch), SPEND_LOG_WRITE_BATCH_MAX_BYTES, SPEND_LOG_WRITE_BATCH_MAX_ROWS
        ):
            try:
                await table.create_many(data=rows)
            except (PrismaError, *DB_RETRY_SAFE_ERROR_TYPES) as e:
                verbose_proxy_logger.warning("DLP event write failed (non-fatal): %s", type(e).__name__)
