"""Tests for .github/scripts/ci/select_affected_tests.py."""

import importlib.util
import sys
from pathlib import Path
from typing import Final

import pytest

_REPO_ROOT: Final = Path(__file__).resolve().parents[2]
_MODULE_PATH: Final = _REPO_ROOT / ".github" / "scripts" / "ci" / "select_affected_tests.py"
_spec: Final = importlib.util.spec_from_file_location("select_affected_tests", _MODULE_PATH)
selector: Final = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = selector
_spec.loader.exec_module(selector)

_ALL: Final = {"mode": "all"}


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    for relative in (
        "tests/unit/proxy/auth/test_user_api_key_auth.py",
        "tests/unit/proxy/hooks/test_other.py",
        "tests/unit/cost/test_pricing.py",
        "tests/unit/test_utils.py",
    ):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("", encoding="utf-8")
    return tmp_path


def _selected(*tests: str) -> dict[str, object]:
    return {"mode": "selected", "tests": list(tests)}


def test_source_file_selects_its_mirrored_test_file(repo: Path) -> None:
    result = selector.plan(["litellm/proxy/auth/user_api_key_auth.py"], repo)
    assert result == _selected("tests/unit/proxy/auth/test_user_api_key_auth.py")


def test_source_file_without_a_mirrored_file_selects_the_closest_test_directory(repo: Path) -> None:
    result = selector.plan(["litellm/proxy/hooks/brand_new_hook.py"], repo)
    assert result == _selected("tests/unit/proxy/hooks")


def test_source_file_in_an_unmirrored_package_falls_back_to_the_nearest_existing_ancestor(repo: Path) -> None:
    result = selector.plan(["litellm/proxy/auth/deeper/new/module.py"], repo)
    assert result == _selected("tests/unit/proxy/auth")


def test_top_level_module_without_any_mirror_selects_a_same_named_test_elsewhere(repo: Path) -> None:
    result = selector.plan(["litellm/pricing.py"], repo)
    assert result == _selected("tests/unit/cost/test_pricing.py")


def test_top_level_module_with_no_test_selects_nothing_rather_than_every_test(repo: Path) -> None:
    result = selector.plan(["litellm/untested_module.py"], repo)
    assert result == _selected()


def test_changed_test_file_selects_itself(repo: Path) -> None:
    result = selector.plan(["tests/unit/cost/test_pricing.py"], repo)
    assert result == _selected("tests/unit/cost/test_pricing.py")


def test_several_changes_are_combined_without_duplicates(repo: Path) -> None:
    result = selector.plan(
        ["litellm/utils.py", "tests/unit/test_utils.py", "litellm/cost/pricing.py"],
        repo,
    )
    assert result == _selected("tests/unit/cost/test_pricing.py", "tests/unit/test_utils.py")


@pytest.mark.parametrize(
    "path",
    ["pyproject.toml", "uv.lock", "litellm/__init__.py", "tests/unit/conftest.py", "litellm/proxy/schema.prisma"],
)
def test_a_change_that_can_affect_any_test_selects_everything(repo: Path, path: str) -> None:
    assert selector.plan(["litellm/utils.py", path], repo) == _ALL


def test_docs_markdown_and_dashboard_changes_do_not_widen_the_selection(repo: Path) -> None:
    result = selector.plan(
        ["litellm/utils.py", "README.md", "docs/guide/index.mdx", "litellm/ui/litellm-dashboard/src/a.tsx"],
        repo,
    )
    assert result == _selected("tests/unit/test_utils.py")


def test_a_diff_with_only_irrelevant_files_selects_no_tests(repo: Path) -> None:
    assert selector.plan(["README.md", "docs/a.md"], repo) == _selected()


def test_all_mode_leaves_the_shard_selection_untouched() -> None:
    selection = "tests/unit/cost tests/unit/proxy --ignore=tests/unit/proxy/db"
    assert selector.narrow(selection, _ALL) == tuple(selection.split())


def test_a_selected_file_inside_a_shard_directory_narrows_the_shard_to_that_file() -> None:
    result = selector.narrow("tests/unit/proxy", _selected("tests/unit/proxy/auth/test_a.py"))
    assert result == ("tests/unit/proxy/auth/test_a.py",)


def test_a_selected_directory_wider_than_the_shard_keeps_the_shard_path() -> None:
    result = selector.narrow("tests/unit/proxy/auth tests/unit/proxy/db", _selected("tests/unit/proxy"))
    assert result == ("tests/unit/proxy/auth", "tests/unit/proxy/db")


def test_a_shard_with_no_selected_test_runs_nothing() -> None:
    assert selector.narrow("tests/unit/llms", _selected("tests/unit/cost/test_pricing.py")) == ()


def test_shard_flags_are_preserved_when_the_shard_runs() -> None:
    selection = "tests/unit/cost tests/unit/core --ignore=tests/unit/core/test_slow.py"
    result = selector.narrow(selection, _selected("tests/unit/cost/test_pricing.py"))
    assert result == ("--ignore=tests/unit/core/test_slow.py", "tests/unit/cost/test_pricing.py")


def test_a_shard_does_not_match_a_sibling_directory_sharing_its_name_prefix() -> None:
    assert selector.narrow("tests/unit/proxy", _selected("tests/unit/proxy_extra/test_a.py")) == ()
