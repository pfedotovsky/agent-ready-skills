# Agent-ready skills repository

## Map

- `skills/onboard-project-ai-ready/` — published skill, scripts, references, and
  template.
- `evals/suites/onboarding.json` — live behavior cases and deterministic grades.
- `evals/fixtures/onboarding/` — isolated fixture repositories.
- `evals/run.py` — dependency-free local Codex runner.

## Verified checks

```bash
gh skill publish --dry-run
python3 evals/run.py --validate --suite onboarding
python3 skills/onboard-project-ai-ready/scripts/inspect_repo.py --root . --format markdown
```

Live evals call the authenticated Codex service and remain manual. Do not add
them to CI. Re-accept a baseline after changing the model, Codex version,
fixtures, criteria, global instructions, or skill behavior.

## Boundaries

- Keep the root instructions short; detailed workflow belongs in the skill.
- Do not weaken deterministic safety grades based on an LLM judgment.
- Do not commit `.eval-results/`, credentials, or machine-specific paths.
