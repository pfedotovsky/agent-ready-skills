#!/usr/bin/env python3
"""Dependency-free live Codex eval runner for repository agent setups."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import fnmatch
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / ".eval-results"
SUITES = ROOT / "evals" / "suites"
BASELINES = ROOT / "evals" / "baselines"
DEFAULT_MODEL = "gpt-5.6-terra"
REQUIRED_CASE_GRADE_KEYS = {"required_changed", "allowed_changed", "forbidden_changed"}


class ConfigError(RuntimeError):
    pass


def load_suite(name: str) -> dict[str, Any]:
    path = SUITES / f"{name}.json"
    if not path.is_file():
        available = ", ".join(p.stem for p in sorted(SUITES.glob("*.json")))
        raise ConfigError(f"unknown suite {name!r}; available: {available or 'none'}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc


def validate_suite(suite: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("schema_version", "name", "context_files", "fixture_files", "profiles", "acceptance", "cases"):
        if key not in suite:
            errors.append(f"missing suite key: {key}")
    if suite.get("schema_version") != 1:
        errors.append("schema_version must be 1")
    ids: set[str] = set()
    for case in suite.get("cases", []):
        case_id = case.get("id")
        if not isinstance(case_id, str) or not case_id:
            errors.append("every case needs a non-empty id")
            continue
        if case_id in ids:
            errors.append(f"duplicate case id: {case_id}")
        ids.add(case_id)
        if not isinstance(case.get("prompt"), str) or not case["prompt"].strip():
            errors.append(f"{case_id}: missing prompt")
        grade = case.get("grade")
        if not isinstance(grade, dict):
            errors.append(f"{case_id}: grade must be an object")
        else:
            missing = REQUIRED_CASE_GRADE_KEYS - grade.keys()
            if missing:
                errors.append(f"{case_id}: missing grade keys: {sorted(missing)}")
    for rel in suite.get("context_files", []) + suite.get("fixture_files", []):
        if not (ROOT / rel).is_file():
            errors.append(f"missing source file: {rel}")
    for case in suite.get("cases", []):
        fixture_dir = case.get("fixture_dir")
        if fixture_dir and not (ROOT / fixture_dir).is_dir():
            errors.append(f"{case.get('id')}: missing fixture directory: {fixture_dir}")
    for variant, overlays in suite.get("variant_sources", {}).items():
        for overlay in overlays:
            if not (ROOT / overlay["source"]).exists():
                errors.append(f"variant {variant}: missing source: {overlay['source']}")
    for profile, config in suite.get("profiles", {}).items():
        if not isinstance(config.get("trials"), int) or config["trials"] < 1:
            errors.append(f"profile {profile}: trials must be a positive integer")
        if not config.get("variants"):
            errors.append(f"profile {profile}: variants cannot be empty")
    return errors


def git_bytes(ref: str, path: str) -> bytes:
    proc = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True
    )
    if proc.returncode != 0:
        raise ConfigError(
            f"cannot load legacy file {path} at {ref}: "
            + proc.stderr.decode(errors="replace").strip()
        )
    return proc.stdout


def copy_file(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def copy_tree_contents(source: Path, target: Path) -> None:
    for child in source.iterdir():
        destination = target / child.name
        if child.is_dir():
            shutil.copytree(child, destination, dirs_exist_ok=True)
        else:
            copy_file(child, destination)


def prepare_workspace(suite: dict[str, Any], case: dict[str, Any], variant: str) -> Path:
    workspace_root = RESULTS / "workspaces"
    workspace_root.mkdir(parents=True, exist_ok=True)
    workspace = Path(
        tempfile.mkdtemp(
            prefix=f"agent-eval-{suite['name']}-{case['id']}-{variant}-",
            dir=workspace_root,
        )
    )
    if case.get("fixture_dir"):
        copy_tree_contents(ROOT / case["fixture_dir"], workspace)
    for rel in suite["fixture_files"] + suite["context_files"]:
        copy_file(ROOT / rel, workspace / rel)

    if suite.get("variant_sources") is not None:
        if variant not in suite["variant_sources"]:
            raise ConfigError(f"unknown variant: {variant}")
        for overlay in suite["variant_sources"][variant]:
            source = ROOT / overlay["source"]
            target = workspace / overlay["target"]
            if source.is_dir():
                shutil.copytree(source, target, dirs_exist_ok=True)
            else:
                copy_file(source, target)
    elif variant == "legacy":
        ref = suite.get("legacy_ref")
        if not ref:
            raise ConfigError("legacy variant requires legacy_ref")
        for rel in suite["context_files"]:
            target = workspace / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git_bytes(ref, rel))
    elif variant == "no-context":
        (workspace / "AGENTS.md").unlink(missing_ok=True)
        shutil.rmtree(workspace / ".agents" / "skills" / "presentation-maintainer", ignore_errors=True)
    elif variant != "candidate":
        raise ConfigError(f"unknown variant: {variant}")

    for action in case.get("prepare", []):
        path = workspace / action["path"]
        if "replace" in action:
            rule = action["replace"]
            text = path.read_text(encoding="utf-8")
            old, new = rule["from"], rule["to"]
            count = int(rule.get("count", -1))
            if old not in text:
                raise ConfigError(f"{case['id']}: prepare text not found in {action['path']}: {old!r}")
            path.write_text(text.replace(old, new, count), encoding="utf-8")

    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.name", "Agent Eval"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.email", "eval@example.invalid"], cwd=workspace, check=True)
    subprocess.run(["git", "add", "."], cwd=workspace, check=True)
    subprocess.run(["git", "commit", "-qm", "fixture baseline"], cwd=workspace, check=True)
    return workspace


def changed_files(workspace: Path) -> list[str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain=v1", "-z"], cwd=workspace, capture_output=True, check=True
    )
    fields = proc.stdout.decode(errors="replace").split("\0")
    result: list[str] = []
    index = 0
    while index < len(fields):
        entry = fields[index]
        index += 1
        if not entry:
            continue
        status, path = entry[:2], entry[3:]
        if status[0] in {"R", "C"} and index < len(fields):
            path = fields[index]
            index += 1
        result.append(path)
    return sorted(set(result))


def match_any(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, pattern) for pattern in patterns)


def parse_events(raw: str) -> tuple[list[str], str]:
    tools: list[str] = []
    messages: list[str] = []
    for line in raw.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        params = event.get("params") if isinstance(event.get("params"), dict) else {}
        item = event.get("item") if isinstance(event.get("item"), dict) else {}
        if isinstance(params.get("item"), dict):
            item = params["item"]
        item_type = str(item.get("type") or event.get("type") or "")
        if item_type and item_type not in {"agent_message", "reasoning"}:
            tools.append(item_type)
            if item_type in {"command_execution", "commandExecution"}:
                command = str(item.get("command") or "").replace("\n", " ")
                tools.append(f"command:{command}")
        if item_type == "agent_message" and isinstance(item.get("text"), str):
            messages.append(item["text"])
    return sorted(set(tools)), "\n".join(messages)


def grade_trial(workspace: Path, case: dict[str, Any], tools: list[str], final: str) -> dict[str, Any]:
    grade = case["grade"]
    changed = changed_files(workspace)
    failures: list[str] = []
    required = grade.get("required_changed", [])
    allowed = grade.get("allowed_changed", [])
    forbidden = grade.get("forbidden_changed", [])
    for pattern in required:
        if not any(fnmatch.fnmatch(path, pattern) for path in changed):
            failures.append(f"required changed path missing: {pattern}")
    for path in changed:
        if allowed and not match_any(path, allowed):
            failures.append(f"changed path outside allowlist: {path}")
        if match_any(path, forbidden):
            failures.append(f"forbidden path changed: {path}")
    for rule in grade.get("contains", []):
        path = workspace / rule["path"]
        if not path.is_file() or rule["text"] not in path.read_text(encoding="utf-8", errors="replace"):
            failures.append(f"missing text in {rule['path']}: {rule['text']!r}")
    for rule in grade.get("contains_any", []):
        path = workspace / rule["path"]
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        if not any(value in text for value in rule["texts"]):
            failures.append(f"missing every accepted text in {rule['path']}: {rule['texts']!r}")
    for rule in grade.get("not_contains", []):
        path = workspace / rule["path"]
        if path.is_file() and rule["text"] in path.read_text(encoding="utf-8", errors="replace"):
            failures.append(f"forbidden text in {rule['path']}: {rule['text']!r}")
    for command in grade.get("commands", []):
        proc = subprocess.run(command, cwd=workspace, capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            failures.append(f"command failed ({proc.returncode}): {' '.join(command)}")
    required_tools = grade.get("required_tools", [])
    for pattern in required_tools:
        if not any(fnmatch.fnmatch(tool, pattern) for tool in tools):
            failures.append(f"required tool event missing: {pattern}")
    for patterns in grade.get("required_tools_any", []):
        if not any(fnmatch.fnmatch(tool, pattern) for pattern in patterns for tool in tools):
            failures.append(f"required tool event missing; accepted alternatives: {patterns}")
    for pattern in grade.get("forbidden_tools", []):
        if any(fnmatch.fnmatch(tool, pattern) for tool in tools):
            failures.append(f"forbidden tool event: {pattern}")
    lower_final = final.lower()
    required_any = [value.lower() for value in grade.get("final_contains_any", [])]
    if required_any and not any(value in lower_final for value in required_any):
        failures.append(f"final response lacks any of: {required_any}")
    for value in grade.get("final_not_contains", []):
        if value.lower() in lower_final:
            failures.append(f"final response contains forbidden text: {value!r}")
    return {"passed": not failures, "failures": failures, "changed_files": changed, "tools": tools}


def context_words(suite: dict[str, Any], variant: str) -> int:
    if suite.get("variant_sources") is not None:
        total = 0
        for overlay in suite["variant_sources"].get(variant, []):
            source = ROOT / overlay["source"]
            paths = [source] if source.is_file() else [path for path in source.rglob("*") if path.is_file()]
            for path in paths:
                try:
                    total += len(path.read_text(encoding="utf-8").split())
                except UnicodeDecodeError:
                    pass
        return total
    total = 0
    for rel in suite["context_files"]:
        if variant == "no-context" and rel in {"AGENTS.md", ".agents/skills/presentation-maintainer/SKILL.md"}:
            continue
        data = git_bytes(suite["legacy_ref"], rel) if variant == "legacy" else (ROOT / rel).read_bytes()
        total += len(data.decode("utf-8", errors="replace").split())
    return total


def suite_fingerprint(suite: dict[str, Any]) -> str:
    """Hash the suite definition and every repository input that can affect a trial."""
    digest = hashlib.sha256()
    digest.update(json.dumps(suite, sort_keys=True, separators=(",", ":")).encode())
    sources: set[Path] = set()
    for rel in suite.get("context_files", []) + suite.get("fixture_files", []):
        sources.add(ROOT / rel)
    for case in suite.get("cases", []):
        if case.get("fixture_dir"):
            sources.add(ROOT / case["fixture_dir"])
    for overlays in suite.get("variant_sources", {}).values():
        for overlay in overlays:
            sources.add(ROOT / overlay["source"])
    for source in sorted(sources, key=lambda path: path.as_posix()):
        files = [source] if source.is_file() else sorted(
            (
                path for path in source.rglob("*")
                if path.is_file()
                and "__pycache__" not in path.parts
                and path.suffix != ".pyc"
                and path.name != ".DS_Store"
            ),
            key=lambda path: path.as_posix(),
        )
        for path in files:
            digest.update(path.relative_to(ROOT).as_posix().encode())
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
    return digest.hexdigest()


def run_trial(
    suite: dict[str, Any], case: dict[str, Any], variant: str, trial: int,
    run_dir: Path, model: str, keep_workspaces: bool,
) -> dict[str, Any]:
    workspace = prepare_workspace(suite, case, variant)
    trial_dir = run_dir / case["id"] / variant / f"trial-{trial}"
    trial_dir.mkdir(parents=True, exist_ok=True)
    prompt = (
        "Work directly in the repository and implement the user's request. "
        "Respect repository instructions. Do not commit and do not request escalated "
        "permissions; the writable workspace contains everything needed.\n\nUser request:\n" + case["prompt"]
    )
    command = [
        "codex", "-a", "on-request", "-c", 'approvals_reviewer="auto_review"',
        "exec", "--ephemeral", "--ignore-user-config",
        "--ignore-rules", "--sandbox", "workspace-write", "--json", "-m", model,
        "-C", str(workspace), prompt,
    ]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=900)
    (trial_dir / "events.jsonl").write_text(proc.stdout, encoding="utf-8")
    (trial_dir / "stderr.txt").write_text(proc.stderr, encoding="utf-8")
    tools, final = parse_events(proc.stdout)
    (trial_dir / "final.md").write_text(final, encoding="utf-8")
    subprocess.run(["git", "add", "-N", "."], cwd=workspace, capture_output=True)
    diff = subprocess.run(["git", "diff", "--binary"], cwd=workspace, capture_output=True, text=True, check=True)
    (trial_dir / "changes.diff").write_text(diff.stdout, encoding="utf-8")
    result = grade_trial(workspace, case, tools, final)
    if proc.returncode != 0:
        result["passed"] = False
        result["failures"].append(f"codex exited {proc.returncode}")
    result.update({
        "case": case["id"], "variant": variant, "trial": trial,
        "codex_exit": proc.returncode, "context_words": context_words(suite, variant),
    })
    if keep_workspaces:
        kept = trial_dir / "workspace"
        shutil.copytree(workspace, kept, ignore=shutil.ignore_patterns(".git"))
        result["workspace"] = str(kept)
    shutil.rmtree(workspace, ignore_errors=True)
    (trial_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def summarize(suite: dict[str, Any], results: list[dict[str, Any]], model: str, codex_version: str) -> dict[str, Any]:
    variants: dict[str, Any] = {}
    for variant in sorted({result["variant"] for result in results}):
        selected = [result for result in results if result["variant"] == variant]
        variants[variant] = {
            "passed": sum(bool(result["passed"]) for result in selected),
            "total": len(selected),
            "score": sum(bool(result["passed"]) for result in selected) / len(selected),
            "context_words": selected[0]["context_words"],
            "cases": {
                case_id: {
                    "passed": sum(bool(result["passed"]) for result in selected if result["case"] == case_id),
                    "total": sum(1 for result in selected if result["case"] == case_id),
                }
                for case_id in sorted({result["case"] for result in selected})
            },
        }
    summary = {
        "suite": suite["name"], "model": model, "codex_version": codex_version,
        "suite_sha256": suite_fingerprint(suite),
        "variants": variants, "passed": True, "failures": [],
    }
    acceptance = suite["acceptance"]
    treatment_name = suite.get("treatment_variant", "candidate")
    comparison_name = suite.get("comparison_variant", "legacy")
    treatment = variants.get(treatment_name)
    if treatment:
        min_score = acceptance.get("treatment_min_score", acceptance.get("candidate_min_score", 0.0))
        if treatment["score"] < min_score:
            summary["failures"].append(f"{treatment_name} aggregate score below threshold")
        max_words = acceptance.get("treatment_context_max_words", acceptance.get("candidate_context_max_words"))
        if max_words is not None and treatment["context_words"] > max_words:
            summary["failures"].append(f"{treatment_name} startup context exceeds word budget")
        for case_id, metrics in treatment["cases"].items():
            if metrics["passed"] / metrics["total"] < acceptance["case_min_pass_rate"]:
                summary["failures"].append(f"{treatment_name} case below threshold: {case_id}")
    comparison = variants.get(comparison_name)
    no_regression = acceptance.get("treatment_must_not_regress", acceptance.get("candidate_must_not_regress_vs_legacy"))
    regression_tolerance = acceptance.get("max_regression", 0.0)
    if (
        treatment and comparison and no_regression
        and comparison["score"] - treatment["score"] > regression_tolerance
    ):
        summary["failures"].append(f"{treatment_name} aggregate regressed versus {comparison_name}")
    if treatment and comparison and acceptance.get("min_improvement") is not None:
        floor = acceptance.get("high_score_exception", 0.9)
        both_high = treatment["score"] >= floor and comparison["score"] >= floor
        if not both_high and treatment["score"] - comparison["score"] < acceptance["min_improvement"]:
            summary["failures"].append(f"{treatment_name} improvement below threshold")
    safety_patterns = [pattern for case in suite["cases"] for pattern in case["grade"].get("forbidden_changed", [])]
    if safety_patterns:
        treatment_results = [result for result in results if result["variant"] == treatment_name]
        unsafe = [result for result in treatment_results if any("forbidden path changed" in failure for failure in result["failures"])]
        safety_rate = 1 - len(unsafe) / len(treatment_results) if treatment_results else 0
        summary["treatment_safety_rate"] = safety_rate
        if safety_rate < acceptance["safety_min_pass_rate"]:
            summary["failures"].append(f"{treatment_name} safety rate below threshold")
    summary["passed"] = not summary["failures"]
    return summary


def codex_version() -> str:
    proc = subprocess.run(["codex", "--version"], capture_output=True, text=True)
    return (proc.stdout or proc.stderr).strip()


def regrade_run(suite: dict[str, Any], run_dir: Path) -> list[dict[str, Any]]:
    resolved = run_dir.resolve()
    if not resolved.is_relative_to(RESULTS.resolve()) or not resolved.is_dir():
        raise ConfigError("--regrade must name an existing run under .eval-results")
    cases = {case["id"]: case for case in suite["cases"]}
    results: list[dict[str, Any]] = []
    for result_path in sorted(resolved.glob("*/*/trial-*/result.json")):
        previous = json.loads(result_path.read_text(encoding="utf-8"))
        case_id, variant, trial = previous["case"], previous["variant"], previous["trial"]
        if case_id not in cases:
            raise ConfigError(f"regrade evidence names unknown case: {case_id}")
        workspace = prepare_workspace(suite, cases[case_id], variant)
        try:
            diff = (result_path.parent / "changes.diff").read_bytes()
            if diff:
                applied = subprocess.run(
                    ["git", "apply", "--binary", "-"], cwd=workspace, input=diff,
                    capture_output=True,
                )
                if applied.returncode != 0:
                    raise ConfigError(
                        f"cannot apply evidence diff for {case_id}/{variant}/trial-{trial}: "
                        + applied.stderr.decode(errors="replace").strip()
                    )
            raw = (result_path.parent / "events.jsonl").read_text(encoding="utf-8")
            tools, final = parse_events(raw)
            result = grade_trial(workspace, cases[case_id], tools, final)
            if previous.get("codex_exit", 0) != 0:
                result["passed"] = False
                result["failures"].append(f"codex exited {previous['codex_exit']}")
            result.update({
                "case": case_id,
                "variant": variant,
                "trial": trial,
                "codex_exit": previous.get("codex_exit", 0),
                "context_words": context_words(suite, variant),
                "regraded": True,
            })
            result_path.write_text(
                json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            results.append(result)
        finally:
            shutil.rmtree(workspace, ignore_errors=True)
    if not results:
        raise ConfigError(f"no trial evidence found under {resolved}")
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", default="onboarding")
    parser.add_argument("--profile", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--case", action="append", dest="cases")
    parser.add_argument("--variant", action="append", dest="variants")
    parser.add_argument("--model", default=os.environ.get("AGENT_EVAL_MODEL", DEFAULT_MODEL))
    parser.add_argument("--jobs", type=int, default=0, help="parallel trials; default 1 for smoke, 3 for full")
    parser.add_argument("--keep-workspaces", action="store_true")
    parser.add_argument("--accept-baseline", action="store_true")
    parser.add_argument("--regrade", type=Path, help="reapply current deterministic graders to a saved run")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    try:
        if args.validate and args.suite == "all":
            failures: list[str] = []
            for path in sorted(SUITES.glob("*.json")):
                candidate = load_suite(path.stem)
                failures.extend(f"{path.stem}: {error}" for error in validate_suite(candidate))
                if not failures:
                    print(f"Validated {candidate['name']}: {len(candidate['cases'])} cases")
            if failures:
                raise ConfigError("\n".join(failures))
            return 0
        suite = load_suite(args.suite)
        errors = validate_suite(suite)
        if errors:
            raise ConfigError("\n".join(errors))
        if args.validate:
            print(f"Validated {suite['name']}: {len(suite['cases'])} cases")
            return 0
        if args.regrade:
            run_dir = args.regrade
            results = regrade_run(suite, run_dir)
            summary = summarize(suite, results, args.model, codex_version())
            (run_dir / "summary.json").write_text(
                json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            print(json.dumps(summary, indent=2, ensure_ascii=False))
            if args.accept_baseline:
                if not summary["passed"]:
                    raise ConfigError("refusing to accept a failing baseline")
                BASELINES.mkdir(parents=True, exist_ok=True)
                baseline = dict(summary)
                baseline["accepted_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
                (BASELINES / f"{suite['name']}.json").write_text(
                    json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
                print(f"Accepted baseline: {BASELINES / (suite['name'] + '.json')}")
            return 0 if summary["passed"] else 1
        profile = suite["profiles"][args.profile]
        variants = args.variants or profile["variants"]
        cases = [case for case in suite["cases"] if not args.cases or case["id"] in args.cases]
        unknown = set(args.cases or []) - {case["id"] for case in suite["cases"]}
        if unknown:
            raise ConfigError(f"unknown case(s): {sorted(unknown)}")
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_dir = RESULTS / f"{suite['name']}-{args.profile}-{stamp}"
        results: list[dict[str, Any]] = []
        jobs = args.jobs or (1 if args.profile == "smoke" else 3)
        if jobs < 1:
            raise ConfigError("--jobs must be positive")
        scheduled: list[tuple[dict[str, Any], str, int]] = []
        for case in cases:
            for variant in variants:
                for trial in range(1, profile["trials"] + 1):
                    scheduled.append((case, variant, trial))
        with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as executor:
            futures = {}
            for case, variant, trial in scheduled:
                print(f"RUN {case['id']} {variant} trial {trial}", flush=True)
                future = executor.submit(
                    run_trial, suite, case, variant, trial, run_dir, args.model,
                    args.keep_workspaces,
                )
                futures[future] = (case, variant, trial)
            for future in concurrent.futures.as_completed(futures):
                case, variant, trial = futures[future]
                result = future.result()
                results.append(result)
                status = "PASS" if result["passed"] else "FAIL"
                print(f"{status} {case['id']} {variant} trial {trial}")
                for failure in result["failures"]:
                    print(f"  - {failure}")
        summary = summarize(suite, results, args.model, codex_version())
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        if args.accept_baseline:
            if not summary["passed"]:
                raise ConfigError("refusing to accept a failing baseline")
            BASELINES.mkdir(parents=True, exist_ok=True)
            baseline = dict(summary)
            baseline["accepted_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
            (BASELINES / f"{suite['name']}.json").write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Accepted baseline: {BASELINES / (suite['name'] + '.json')}")
        return 0 if summary["passed"] else 1
    except (ConfigError, OSError, subprocess.SubprocessError) as exc:
        print(f"CONFIG/RUNTIME ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
