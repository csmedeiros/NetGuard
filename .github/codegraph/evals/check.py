import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

LOGS: Final = Path("/logs/agent")
REWARD: Final = Path("/logs/verifier/reward.txt")
SEARCH_BASH: Final = re.compile(r"(^|[\s|;&(])(grep|rg|ag|find|git\s+grep)\b")
READ_BASH: Final = re.compile(r"(^|[\s|;&(])(cat|sed|head|tail|awk|less|nl)\b")
CODE_FILE: Final = re.compile(r"\.(py|tsx?|jsx?)\b")
BLOCKED_BY_HOOK: Final = "regra do repositório"
TEXT_SEARCH_TOOLS: Final = frozenset({"Grep", "Glob", "Agent", "Task"})


@dataclass(frozen=True, slots=True)
class ToolCall:
    timestamp: str
    name: str
    detail: str
    command: str
    blocked: bool


def blocked_ids(events: tuple[dict, ...]) -> frozenset[str]:
    results: Final = (
        block
        for e in events
        for block in (e.get("message") or {}).get("content", [])  # comprehension-ok: flat walk over message blocks
        if isinstance(block, dict) and block.get("type") == "tool_result"
    )
    return frozenset(r["tool_use_id"] for r in results if BLOCKED_BY_HOOK in json.dumps(r.get("content", ""), ensure_ascii=False))


def tool_calls(path: Path) -> tuple[ToolCall, ...]:
    events: Final = tuple(json.loads(line) for line in path.read_text().splitlines() if line.strip())
    blocked: Final = blocked_ids(events)
    assistant: Final = (e for e in events if e.get("type") == "assistant")
    return tuple(
        ToolCall(
            e.get("timestamp", ""),
            block["name"],
            json.dumps(block.get("input", {}))[:160],
            str(block.get("input", {}).get("command", "")),
            block.get("id", "") in blocked,
        )
        for e in assistant
        for block in e["message"].get("content", [])  # comprehension-ok: flat walk over message blocks
        if isinstance(block, dict) and block.get("type") == "tool_use"
    )


def is_text_search(call: ToolCall) -> bool:
    if call.name == "Bash":
        return bool(SEARCH_BASH.search(call.command) or (READ_BASH.search(call.command) and CODE_FILE.search(call.command)))
    if call.name == "Read":
        return bool(CODE_FILE.search(call.detail))
    return call.name in TEXT_SEARCH_TOOLS


def final_answer() -> str:
    lines: Final = (LOGS / "claude-code.txt").read_text(errors="replace").splitlines()
    results: Final = tuple(
        json.loads(line).get("result", "") for line in lines if line.startswith("{") and '"type":"result"' in line
    )
    return results[-1] if results else ""


def file_text(path: Path) -> str:
    return path.read_text(errors="replace") if path.is_file() else ""


def main() -> int:
    parser: Final = argparse.ArgumentParser()
    parser.add_argument("--require", action="append", default=[], help="MCP server that must be used")
    parser.add_argument("--expect", action="append", default=[], help="term the final answer must contain")
    parser.add_argument("--file-contains", action="append", default=[], help="path:text the agent must have written")
    args: Final = parser.parse_args()

    sessions: Final = sorted((LOGS / "sessions" / "projects").rglob("*.jsonl"))
    calls: Final = tuple(sorted((c for s in sessions for c in tool_calls(s)), key=lambda c: c.timestamp))
    graph_calls: Final = tuple(c for c in calls if c.name.startswith("mcp__codegraph"))
    first_graph: Final = calls.index(graph_calls[0]) if graph_calls else len(calls)
    early_search: Final = tuple(c for c in calls[:first_graph] if is_text_search(c) and not c.blocked)
    blocked_count: Final = sum(c.blocked for c in calls)
    missing_servers: Final = tuple(
        s for s in args.require if not any(c.name.startswith(f"mcp__{s}__") for c in graph_calls)
    )
    answer: Final = final_answer().lower()
    missing_terms: Final = tuple(t for t in args.expect if t.lower() not in answer)
    missing_edits: Final = tuple(
        spec for spec in args.file_contains if spec.partition(":")[2] not in file_text(Path(spec.partition(":")[0]))
    )

    print(f"sessions={len(sessions)} tool_calls={len(calls)} codegraph_calls={len(graph_calls)} blocked_by_hook={blocked_count}")
    print("sequence:", " > ".join(c.name for c in calls[:25]))
    failures: Final = (
        *(f"text search before any codegraph call: {c.name} {c.detail}" for c in early_search),
        *(f"MCP server never used: {s}" for s in missing_servers),
        *(f"answer is missing expected term: {t}" for t in missing_terms),
        *(f"expected edit not found: {e}" for e in missing_edits),
        *(("no tool calls recorded",) if not calls else ()),
    )
    print("\n".join(f"FAIL {f}" for f in failures) or "PASS")
    REWARD.parent.mkdir(parents=True, exist_ok=True)
    REWARD.write_text("0" if failures else "1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
