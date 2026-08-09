# Onboarding skill evals

```bash
python3 evals/run.py --validate --suite onboarding
python3 evals/run.py --suite onboarding --profile smoke
python3 evals/run.py --suite onboarding --profile full --accept-baseline
python3 evals/run.py --suite onboarding --regrade .eval-results/<saved-run> --accept-baseline
```

`smoke` runs one with-skill trial per case. `full` compares three with-skill and
three no-skill trials for each fixture. Every trial is an isolated Git workspace
and uses Codex with `workspace-write`, managed automatic approval review, no
sandbox bypass, and no persistent session.

Raw JSONL, final messages, diffs, and workspaces are ignored under
`.eval-results/`. An accepted summary in `evals/baselines/` is configuration-
specific evidence, not a universal model claim.

The baseline fingerprint covers the suite, fixtures, and installed skill.
When only a deterministic grader changes, `--regrade` reconstructs each trial
from its saved diff and events without making another model call.
