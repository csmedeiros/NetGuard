"""Tests for .github/scripts/ci/check_feature_map.py."""

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Final

_REPO_ROOT: Final = Path(__file__).resolve().parents[2]
_MODULE_PATH: Final = _REPO_ROOT / ".github" / "scripts" / "ci" / "check_feature_map.py"
_spec: Final = importlib.util.spec_from_file_location("check_feature_map", _MODULE_PATH)
gate: Final = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gate
_spec.loader.exec_module(gate)

_MAP: Final = """# Feature map

## F1 DLP API

- **Próprios:**
  - `app/dlp/**`
- **Contato com o upstream:**
  - `app/core/routes.py`
- **Rotas:** `GET /dlp/events`

## Adaptações do fork

- **Branch padrão:**
  - `.github/workflows/*.yml`
"""
_TRACKED: Final = frozenset(
    {"app/dlp/api.py", "app/core/routes.py", "app/core/other.py", ".github/workflows/ci.yml", gate.MAP_PATH}
)


def _check(*changes: tuple[str, str], labels: frozenset[str] = frozenset(), map_text: str = _MAP):
    return gate.check(map_text, _TRACKED, tuple(gate.Change(s, p) for s, p in changes), labels)


def _kinds(violations) -> tuple[str, ...]:
    return tuple(v.kind for v in violations)


def test_feature_change_without_map_update_fails_and_names_the_feature() -> None:
    violations = _check(("M", "app/core/routes.py"))
    assert _kinds(violations) == ("map-not-updated",)
    assert "F1 DLP API" in violations[0].message


def test_feature_change_with_map_update_passes() -> None:
    assert _check(("M", "app/dlp/api.py"), ("M", gate.MAP_PATH)) == ()


def test_deleting_a_feature_file_also_requires_a_map_update() -> None:
    assert _kinds(_check(("D", "app/dlp/old.py"))) == ("map-not-updated",)


def test_file_outside_every_feature_needs_no_map_update() -> None:
    assert _check(("M", "app/core/other.py"), ("M", ".github/workflows/ci.yml")) == ()


def test_new_file_that_no_section_lists_is_uncovered() -> None:
    violations = _check(("A", "app/netguard_extra.py"), ("M", gate.MAP_PATH))
    assert _kinds(violations) == ("uncovered",)
    assert "app/netguard_extra.py" in violations[0].message


def test_new_file_under_a_feature_glob_is_covered() -> None:
    assert _check(("A", "app/dlp/sub/new.py"), ("M", gate.MAP_PATH)) == ()


def test_map_path_that_matches_no_file_is_dead_even_on_an_upstream_sync() -> None:
    map_text = _MAP.replace("`app/core/routes.py`", "`app/core/gone.py`")
    violations = _check(labels=frozenset({gate.UPSTREAM_SYNC_LABEL}), map_text=map_text)
    assert _kinds(violations) == ("dead-path",)
    assert "app/core/gone.py" in violations[0].message


def test_no_feature_change_label_skips_the_map_update_but_not_coverage() -> None:
    labels = frozenset({gate.NO_FEATURE_CHANGE_LABEL})
    assert _check(("M", "app/dlp/api.py"), labels=labels) == ()
    assert _kinds(_check(("A", "app/netguard_extra.py"), labels=labels)) == ("uncovered",)


def test_upstream_sync_label_skips_map_update_and_coverage() -> None:
    labels = frozenset({gate.UPSTREAM_SYNC_LABEL})
    assert _check(("M", "app/dlp/api.py"), ("A", "app/upstream_new.py"), labels=labels) == ()


def test_inline_route_text_is_not_read_as_a_path() -> None:
    sections = gate.parse_sections(_MAP)
    assert [s.patterns for s in sections] == [("app/dlp/**", "app/core/routes.py"), (".github/workflows/*.yml",)]
    assert [s.is_feature for s in sections] == [True, False]


def test_committed_feature_map_has_no_dead_paths() -> None:
    tracked = frozenset(subprocess.run(["git", "ls-files"], cwd=_REPO_ROOT, capture_output=True, text=True).stdout.split("\n"))
    map_text = (_REPO_ROOT / gate.MAP_PATH).read_text(encoding="utf-8")
    assert gate.check(map_text, tracked, (), frozenset()) == ()


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def _run_cli(repo: Path, base: str, labels: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(_MODULE_PATH), "--base", base, "--labels", labels],
        cwd=repo,
        capture_output=True,
        text=True,
    )


def test_cli_fails_a_pr_that_edits_feature_code_and_passes_once_the_map_changes(tmp_path: Path) -> None:
    for relative in (*sorted(_TRACKED - {gate.MAP_PATH}),):
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text("v1\n", encoding="utf-8")
    (tmp_path / gate.MAP_PATH).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / gate.MAP_PATH).write_text(_MAP, encoding="utf-8")
    _git(tmp_path, "init", "-q", "-b", "master")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "base")
    base = _git(tmp_path, "rev-parse", "HEAD")

    (tmp_path / "app/dlp/api.py").write_text("v2\n", encoding="utf-8")
    _git(tmp_path, "commit", "-qam", "feature change")
    failing = _run_cli(tmp_path, base)
    assert failing.returncode == 1
    assert "::error::map-not-updated: app/dlp/api.py belongs to F1 DLP API" in failing.stdout
    assert _run_cli(tmp_path, base, labels=f"bug, {gate.NO_FEATURE_CHANGE_LABEL}").returncode == 0

    (tmp_path / gate.MAP_PATH).write_text(_MAP + "\n", encoding="utf-8")
    _git(tmp_path, "commit", "-qam", "map update")
    assert _run_cli(tmp_path, base).returncode == 0
