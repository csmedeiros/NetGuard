"""Fail a pull request that changes NetGuard feature code without keeping .github/netguard/FEATURE_MAP.md in step."""

import argparse
import fnmatch
import re
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal

MAP_PATH: Final = ".github/netguard/FEATURE_MAP.md"
UPSTREAM_SYNC_LABEL: Final = "upstream-sync"
NO_FEATURE_CHANGE_LABEL: Final = "no-feature-change"

_SECTION: Final = re.compile(r"^## (.+)$", re.M)
_PATH_ITEM: Final = re.compile(r"^\s*- `([^`]+)`", re.M)
_STATUS: Final[Mapping[str, Literal["A", "M", "D"]]] = MappingProxyType({"A": "A", "M": "M", "D": "D"})


@dataclass(frozen=True, slots=True)
class Section:
    title: str
    is_feature: bool
    patterns: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Change:
    status: Literal["A", "M", "D"]
    path: str


@dataclass(frozen=True, slots=True)
class Violation:
    kind: Literal["map-not-updated", "uncovered", "dead-path"]
    message: str


def _is_path(token: str) -> bool:
    return "/" in token or "." in token


def parse_sections(map_text: str) -> tuple[Section, ...]:
    headings: Final = tuple(_SECTION.finditer(map_text))
    bodies: Final = tuple(
        map_text[heading.end() : (headings[i + 1].start() if i + 1 < len(headings) else len(map_text))]
        for i, heading in enumerate(headings)
    )
    return tuple(
        Section(
            title=heading.group(1).strip(),
            is_feature=re.match(r"F\d+ ", heading.group(1)) is not None,
            patterns=tuple(token for token in _PATH_ITEM.findall(body) if _is_path(token)),
        )
        for heading, body in zip(headings, bodies)
    )


def matches(pattern: str, path: str) -> bool:
    return fnmatch.fnmatchcase(path, pattern)


def _owners(path: str, sections: tuple[Section, ...]) -> tuple[str, ...]:
    return tuple(s.title for s in sections if s.is_feature and any(matches(p, path) for p in s.patterns))


def check(
    map_text: str, tracked: frozenset[str], changes: tuple[Change, ...], labels: frozenset[str]
) -> tuple[Violation, ...]:
    sections: Final = parse_sections(map_text)
    patterns: Final = tuple(p for s in sections for p in s.patterns)
    map_changed: Final = any(c.path == MAP_PATH for c in changes)
    sync: Final = UPSTREAM_SYNC_LABEL in labels
    skip_map_update: Final = sync or NO_FEATURE_CHANGE_LABEL in labels

    dead: Final = tuple(
        Violation("dead-path", f"{p} is in {MAP_PATH} but matches no file in the tree")
        for p in dict.fromkeys(patterns)
        if not any(matches(p, f) for f in tracked)
    )
    owned: Final = tuple((c.path, _owners(c.path, sections)) for c in changes if c.path != MAP_PATH)
    stale: Final = (
        ()
        if map_changed or skip_map_update
        else tuple(
            Violation("map-not-updated", f"{path} belongs to {', '.join(owners)}. Update {MAP_PATH} in this PR")
            for path, owners in owned
            if owners
        )
    )
    uncovered: Final = (
        ()
        if sync
        else tuple(
            Violation("uncovered", f"{c.path} is new and no section of {MAP_PATH} lists it")
            for c in changes
            if c.status == "A" and c.path != MAP_PATH and not any(matches(p, c.path) for p in patterns)
        )
    )
    return (*dead, *stale, *uncovered)


def _git(*args: str) -> str:
    return subprocess.run(("git", *args), capture_output=True, text=True, check=True).stdout


def _changes(base: str) -> tuple[Change, ...]:
    lines: Final = _git("diff", "--name-status", "--no-renames", f"{base}...HEAD").splitlines()
    return tuple(Change(status=_STATUS[line[0]], path=line.split("\t", 1)[1]) for line in lines if line[:1] in _STATUS)


def main() -> int:
    parser: Final = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="base commit of the pull request")
    parser.add_argument("--labels", default="", help="comma separated pull request labels")
    args: Final = parser.parse_args()
    with open(MAP_PATH, encoding="utf-8") as handle:
        map_text: Final = handle.read()
    violations: Final = check(
        map_text,
        frozenset(_git("ls-files").splitlines()),
        _changes(args.base),
        frozenset(label.strip() for label in args.labels.split(",") if label.strip()),
    )
    for violation in violations:
        print(f"::error::{violation.kind}: {violation.message}")
    if violations:
        print(
            f"Bug fixes and refactors that keep every feature as described can use the {NO_FEATURE_CHANGE_LABEL} "
            f"label. Upstream syncs use the {UPSTREAM_SYNC_LABEL} label."
        )
        return 1
    print(f"{MAP_PATH} is consistent with this pull request.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
