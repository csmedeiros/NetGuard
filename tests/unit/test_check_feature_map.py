"""Tests for .github/scripts/ci/check_feature_map.py."""

import importlib.util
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


def test_added_feature_file_without_map_update_fails() -> None:
    assert _kinds(_check(("A", "app/dlp/new.py"))) == ("map-not-updated",)


def test_newly_added_map_is_neither_uncovered_nor_owned() -> None:
    assert _check(("A", gate.MAP_PATH)) == ()


def test_rename_out_of_a_feature_is_read_as_delete_plus_add_and_fails() -> None:
    changes = gate.parse_name_status("D\0app/dlp/api.py\0A\0app/core/api.py\0")
    assert changes == (gate.Change("D", "app/dlp/api.py"), gate.Change("A", "app/core/api.py"))
    violations = gate.check(_MAP, _TRACKED, changes, frozenset())
    assert _kinds(violations) == ("map-not-updated", "uncovered")


def test_name_status_keeps_names_with_tabs_spaces_and_non_ascii_unescaped() -> None:
    changes = gate.parse_name_status("M\0app/dlp/caf\u00e9 \t1.py\0T\0app/link\0")
    assert changes == (gate.Change("M", "app/dlp/caf\u00e9 \t1.py"),)


def test_paths_split_on_nul_and_drop_the_trailing_empty_entry() -> None:
    assert gate.parse_paths("a b.py\0dir/c\u00e9.py\0") == frozenset({"a b.py", "dir/c\u00e9.py"})


def test_empty_diff_only_checks_dead_paths() -> None:
    assert gate.check(_MAP, _TRACKED, gate.parse_name_status(""), frozenset()) == ()


def test_committed_feature_map_paths_all_exist_in_the_repository() -> None:
    map_text = (_REPO_ROOT / gate.MAP_PATH).read_text(encoding="utf-8")
    patterns = tuple(p for s in gate.parse_sections(map_text) for p in s.patterns)
    missing = tuple(p for p in patterns if next(_REPO_ROOT.glob(p), None) is None)
    assert patterns
    assert missing == ()
