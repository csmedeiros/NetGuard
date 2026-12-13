#!/usr/bin/env python3
import json
import os
import re
import sys

UI_DIR = "litellm/ui/litellm-dashboard"
CODE_FILE = re.compile(r"\.(py|tsx?|jsx?)\b")
SEARCH = re.compile(r"(^|[\s|;&(])(grep|rg|ag|find|git\s+grep)\b")
READ_CODE = re.compile(r"(^|[\s|;&(])(cat|sed|head|tail|awk|less|nl)\b")

data = json.load(sys.stdin)
tool = data.get("tool_name", "")
inp = data.get("tool_input") or {}
root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")

if not os.path.exists(os.path.join(root, ".github", "codegraph", "bin", "codegraph")):
    sys.exit(0)


def target_text() -> str | None:
    if tool in ("Grep", "Glob"):
        return json.dumps(inp)
    if tool == "Read":
        path = inp.get("file_path", "")
        return path if CODE_FILE.search(path) else None
    if tool == "Bash":
        cmd = inp.get("command", "")
        return cmd if SEARCH.search(cmd) or (READ_CODE.search(cmd) and CODE_FILE.search(cmd)) else None
    if tool in ("Agent", "Task"):
        return json.dumps(inp)
    return None


text = target_text()
if text is None:
    sys.exit(0)

server = "codegraph-ui" if UI_DIR in text or "ui/litellm-dashboard" in text else "codegraph"
try:
    with open(data.get("transcript_path") or "", encoding="utf-8", errors="replace") as f:
        used = f'"name":"mcp__{server}__' in f.read().replace('": "', '":"')
except OSError:
    used = True

if used:
    sys.exit(0)

scope = "do dashboard (litellm/ui/litellm-dashboard)" if server == "codegraph-ui" else "Python (litellm/)"
print(json.dumps({"hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": (
        f"Explore o código {scope} primeiro pelo MCP {server} (regra do repositório). "
        f"Carregue com ToolSearch 'select:mcp__{server}__search_symbols,mcp__{server}__find_callers' "
        f"e comece por search_symbols com o vocabulário do pedido. Busca textual fica liberada depois."
    ),
}}))
sys.exit(0)
