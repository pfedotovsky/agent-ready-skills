#!/usr/bin/env python3
"""Read-only repository inventory for agent onboarding."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any


SKIP_DIRS = {
    ".git", ".hg", ".svn", ".idea", ".vscode", "node_modules", "vendor",
    ".venv", "venv", "dist", "build", "target", "coverage", ".next",
    ".tox", ".mypy_cache", ".pytest_cache", "__pycache__", ".eval-results",
}
INSTRUCTION_NAMES = {
    "AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules",
    "copilot-instructions.md",
}
MANIFESTS: dict[str, str] = {
    "package.json": "node",
    "pyproject.toml": "python",
    "requirements.txt": "python",
    "uv.lock": "python",
    "Pipfile": "python",
    "go.mod": "go",
    "Cargo.toml": "rust",
    "pom.xml": "java",
    "build.gradle": "java",
    "build.gradle.kts": "kotlin",
    "*.sln": "dotnet",
    "*.csproj": "dotnet",
}
TASK_FILES = {
    "Makefile", "makefile", "justfile", "Justfile", "Taskfile.yml",
    "Taskfile.yaml", "package.json", "pyproject.toml", "tox.ini",
    "noxfile.py", "docker-compose.yml", "docker-compose.yaml", "compose.yml",
}


def visible_files(root: Path, max_depth: int) -> list[Path]:
    result: list[Path] = []
    root_depth = len(root.parts)
    for current, dirs, files in os.walk(root):
        current_path = Path(current)
        depth = len(current_path.parts) - root_depth
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and depth < max_depth)
        for name in sorted(files):
            result.append(current_path / name)
    return result


def matches_manifest(path: Path) -> str | None:
    for pattern, stack in MANIFESTS.items():
        if path.match(pattern):
            return stack
    return None


def inspect(root: Path, max_depth: int) -> dict[str, Any]:
    files = visible_files(root, max_depth)
    rel = lambda path: path.relative_to(root).as_posix()
    instructions = [
        rel(path) for path in files
        if "/templates/" not in f"/{rel(path)}"
        and (path.name in INSTRUCTION_NAMES
        or rel(path) == ".github/copilot-instructions.md"
        or ".github/instructions/" in rel(path))
    ]
    manifests = []
    stacks: set[str] = set()
    for path in files:
        stack = matches_manifest(path)
        if stack:
            manifests.append({"path": rel(path), "stack": stack})
            stacks.add(stack)
    ci = [rel(path) for path in files if rel(path).startswith(".github/workflows/")]
    task_files = [rel(path) for path in files if path.name in TASK_FILES]
    readmes = [rel(path) for path in files if path.name.lower().startswith("readme")]
    source_roots = [
        name for name in ("src", "lib", "app", "apps", "packages", "services", "cmd", "internal", "tests", "test")
        if (root / name).exists()
    ]
    return {
        "root": str(root),
        "instructions": sorted(instructions),
        "stacks": sorted(stacks),
        "manifests": sorted(manifests, key=lambda item: item["path"]),
        "task_files": sorted(task_files),
        "ci": sorted(ci),
        "readmes": sorted(readmes),
        "source_roots": source_roots,
    }


def markdown(data: dict[str, Any]) -> str:
    lines = ["# Repository inventory", ""]
    for key, title in (
        ("instructions", "Existing instructions"), ("stacks", "Detected stacks"),
        ("task_files", "Task entry points"), ("ci", "CI workflows"),
        ("readmes", "README files"), ("source_roots", "Source roots"),
    ):
        lines.append(f"## {title}")
        values = data[key]
        lines.extend(f"- `{value}`" for value in values) if values else lines.append("- None found")
        lines.append("")
    lines.append("## Manifests")
    if data["manifests"]:
        lines.extend(f"- `{item['path']}` ({item['stack']})" for item in data["manifests"])
    else:
        lines.append("- None found")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--max-depth", type=int, default=4)
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        parser.error(f"not a directory: {root}")
    data = inspect(root, args.max_depth)
    if args.format == "json":
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(markdown(data), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
