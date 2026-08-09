#!/usr/bin/env python3
"""Deterministic checks for a repository's active agent setup."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


MAX_ROOT_WORDS = 1200
PLACEHOLDER_PATTERNS = (
    re.compile(r"<[-A-Z_ ]{3,}>", re.IGNORECASE),
    re.compile(r"\b(?:TBD|FIXME|CHANGEME)\b", re.IGNORECASE),
    re.compile(r"\{\{[^}]+\}\}"),
)
PATH_TOKEN = re.compile(r"`([^`\n]+(?:/[^`\n]+)+)`")
IGNORED_PATH_PREFIXES = ("http://", "https://", "localhost:", "127.0.0.1:")


def check(root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    agents = root / "AGENTS.md"
    if not agents.is_file():
        errors.append("root AGENTS.md is missing")
        return {"passed": False, "errors": errors, "warnings": warnings}
    text = agents.read_text(encoding="utf-8")
    words = len(text.split())
    if words > MAX_ROOT_WORDS:
        errors.append(f"root AGENTS.md has {words} words; maximum is {MAX_ROOT_WORDS}")
    for pattern in PLACEHOLDER_PATTERNS:
        match = pattern.search(text)
        if match:
            errors.append(f"placeholder remains in AGENTS.md: {match.group(0)!r}")
    lowered = text.lower()
    for generic in ("decision-log.md", "decision log", "changelog.md", "memory.md"):
        if generic in lowered and not (root / generic).exists():
            warnings.append(f"AGENTS.md references optional governance artifact: {generic}")
    for token in PATH_TOKEN.findall(text):
        if token.startswith(IGNORED_PATH_PREFIXES) or token.startswith("/"):
            continue
        if any(char in token for char in (" ", "|", "*", "$", "(")):
            continue
        candidate = root / token.rstrip(".,:;")
        if not candidate.exists():
            warnings.append(f"referenced path does not exist: {token}")
    return {"passed": not errors, "words": words, "errors": errors, "warnings": sorted(set(warnings))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    result = check(root)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        for error in result["errors"]:
            print(f"ERROR: {error}")
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")
        if result["passed"]:
            print(f"Agent setup check passed ({result['words']} words in root AGENTS.md).")
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
