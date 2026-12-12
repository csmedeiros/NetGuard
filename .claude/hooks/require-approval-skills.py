#!/usr/bin/env python3
"""PreToolUse: exige aprovação humana para qualquer escrita em .claude/skills/ deste repositório."""
import json, os, re, sys

data = json.load(sys.stdin)
tool, inp = data.get("tool_name", ""), data.get("tool_input", {}) or {}
root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".")
cwd = os.path.realpath(data.get("cwd") or root)
# Protegidos: as skills e a própria política (sem isso um agente desligaria o hook antes de escrever nas skills).
PROTECTED = [os.path.join(root, ".claude", x) for x in ("skills", "hooks", "settings.json")]

def touches(path: str) -> bool:
    if not path:
        return False
    p = os.path.realpath(os.path.join(cwd, os.path.expanduser(path)))
    return any(p == t or p.startswith(t + os.sep) for t in PROTECTED)

hit = False
if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
    hit = touches(inp.get("file_path") or inp.get("notebook_path") or "")
elif tool == "Bash":
    # Conservador: comando que cite um caminho protegido, ou rodado dentro dele, pede aprovação.
    cmd = inp.get("command", "")
    hit = touches(".") or bool(re.search(r"\.claude/(skills|hooks|settings\.json)", cmd)) or (
        cwd == os.path.join(root, ".claude") and bool(re.search(r"(^|[\s'\"=/])(skills|hooks|settings\.json)\b", cmd)))

if hit:
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": "Escrita em .claude/skills (ou na política .claude/hooks, .claude/settings.json) exige aprovação humana (política do repositório).",
    }}))
sys.exit(0)
