#!/usr/bin/env python3
"""Pick the unit tests a pull request's diff can affect, and narrow a CI shard to them.

`tests/unit/` mirrors `litellm/`, so a changed source file selects its mirrored test file when one exists,
otherwise the closest mirrored test directory, and a changed test file selects itself. Effects that cross
modules are left to the full suite that runs on the merge queue and on `main`.

`plan` reads changed file paths (one per line) and prints `{"mode": "all"}` when a changed file is not plain
Python under `litellm/` or a unit test (config, lockfiles, fixtures, conftest and the root package `__init__`
can change any test), or `{"mode": "selected", "tests": [...]}` otherwise.

`narrow` prints a shard's pytest selection reduced to the selected tests inside that shard, or nothing when
the shard has none.

Usage
-----
    python3 select_affected_tests.py plan < changed_files.txt
    python3 select_affected_tests.py narrow --selection "tests/unit/cost" --plan '{"mode": "all"}'
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections.abc import Iterable, Mapping
from itertools import product
from typing import Final

REPO_ROOT: Final = pathlib.Path(__file__).resolve().parents[3]
SOURCE_ROOT: Final = pathlib.PurePosixPath("litellm")
TEST_ROOT: Final = pathlib.PurePosixPath("tests/unit")
ROOT_PACKAGE_INIT: Final = "litellm/__init__.py"
IRRELEVANT_SUFFIXES: Final = (".md", ".mdx")
IRRELEVANT_PREFIXES: Final = ("docs/", "litellm/ui/")


def is_irrelevant(path: str) -> bool:
    return path.endswith(IRRELEVANT_SUFFIXES) or path.startswith(IRRELEVANT_PREFIXES)


def is_test_file(path: str) -> bool:
    posix: Final = pathlib.PurePosixPath(path)
    return posix.is_relative_to(TEST_ROOT) and posix.name.startswith("test_") and posix.suffix == ".py"


def is_selectable(path: str) -> bool:
    posix: Final = pathlib.PurePosixPath(path)
    is_source: Final = posix.is_relative_to(SOURCE_ROOT) and posix.suffix == ".py" and path != ROOT_PACKAGE_INIT
    return is_source or is_test_file(path)


def closest_test_dir(directory: pathlib.PurePosixPath, repo_root: pathlib.Path) -> pathlib.PurePosixPath | None:
    candidates: Final = (directory, *directory.parents)
    return next(
        (c for c in candidates if c.is_relative_to(TEST_ROOT) and c != TEST_ROOT and (repo_root / c).is_dir()),
        None,
    )


def same_named_tests(name: str, repo_root: pathlib.Path) -> tuple[str, ...]:
    found: Final = (repo_root / TEST_ROOT).rglob(f"test_{name}")
    return tuple(sorted(p.relative_to(repo_root).as_posix() for p in found))


def tests_for(path: str, repo_root: pathlib.Path) -> tuple[str, ...]:
    if is_test_file(path):
        return (path,)
    relative: Final = pathlib.PurePosixPath(path).relative_to(SOURCE_ROOT)
    mirror_dir: Final = TEST_ROOT / relative.parent
    mirror_file: Final = mirror_dir / f"test_{relative.name}"
    if (repo_root / mirror_file).is_file():
        return (mirror_file.as_posix(),)
    closest: Final = closest_test_dir(mirror_dir, repo_root)
    return (closest.as_posix(),) if closest else same_named_tests(relative.name, repo_root)


def plan(changed_files: Iterable[str], repo_root: pathlib.Path = REPO_ROOT) -> Mapping[str, object]:
    relevant: Final = tuple(path for path in changed_files if path and not is_irrelevant(path))
    if not all(is_selectable(path) for path in relevant):
        return {"mode": "all"}
    return {"mode": "selected", "tests": sorted({test for path in relevant for test in tests_for(path, repo_root)})}


def is_inside(path: str, root: str) -> bool:
    return pathlib.PurePosixPath(path).is_relative_to(root)


def narrower_of(test: str, shard_path: str) -> str | None:
    if is_inside(test, shard_path):
        return test
    return shard_path if is_inside(shard_path, test) else None


def narrow(selection: str, selected_plan: Mapping[str, object]) -> tuple[str, ...]:
    tokens: Final = tuple(selection.split())
    if selected_plan.get("mode") != "selected":
        return tokens
    tests: Final = selected_plan.get("tests", [])
    assert isinstance(tests, list)
    flags: Final = tuple(t for t in tokens if t.startswith("-"))
    shard_paths: Final = tuple(t for t in tokens if not t.startswith("-"))
    narrowed: Final = (narrower_of(test, shard) for test, shard in product(tests, shard_paths))
    inside: Final = sorted({found for found in narrowed if found})
    return (*flags, *inside) if inside else ()


def main(argv: list[str]) -> int:
    parser: Final = argparse.ArgumentParser()
    sub: Final = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan")
    narrow_parser: Final = sub.add_parser("narrow")
    narrow_parser.add_argument("--selection", required=True)
    narrow_parser.add_argument("--plan", required=True)
    args: Final = parser.parse_args(argv)
    if args.command == "plan":
        sys.stdout.write(json.dumps(plan(line.strip() for line in sys.stdin), separators=(",", ":")) + "\n")
        return 0
    sys.stdout.write(" ".join(narrow(args.selection, json.loads(args.plan))) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
