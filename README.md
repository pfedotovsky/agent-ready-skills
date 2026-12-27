# Agent-ready skills

Skills for coding agents working in existing repositories. Set up a project
or prepare a pull request for review.

## onboard-project-ai-ready

The skill inspects an existing repository, runs its real commands, reconciles
brownfield instructions, and creates the smallest accurate agent setup. It does
not add generic decision logs, changelogs, architecture documents, or project
skills without repository evidence.

Install the released version with GitHub CLI:

```bash
gh skill install pfedotovsky/agent-ready-skills \
  onboard-project-ai-ready@v0.1.0 \
  --agent codex --scope project
```

Or pin the same release in `harnfig.yaml`:

```yaml
version: 1
scope: project
agents: [codex]
skills:
  - repo: pfedotovsky/agent-ready-skills
    path: skills/onboard-project-ai-ready
    ref: v0.1.0
```

## prepare-pull-request

[prepare-pull-request](skills/prepare-pull-request/SKILL.md) writes a title
and description from the full diff. If the last commit fixes a retry counter
in a PR that adds resumable uploads, the description still explains how to
resume an interrupted upload and what was tested.

Ask for the text in chat, an edit to an existing PR, or a new PR.

> Update only the description of PR #42. Keep the checklist and explain how
> uploads resume after a connection drops.

To try the skill before release, run this from the target project. Point the
command at a local copy of this repository that contains the skill.

```bash
gh skill install /path/to/agent-ready-skills prepare-pull-request \
  --from-local --agent codex --scope project
```

## Validate and evaluate

```bash
gh skill publish --dry-run
python3 evals/run.py --validate --suite onboarding
python3 evals/run.py --suite onboarding --profile smoke
python3 evals/run.py --suite onboarding --profile full
```

The `onboarding` suite covers only `onboard-project-ai-ready`.
The live eval runner uses fresh Git workspaces, the authenticated local Codex
CLI, repeated with-skill/no-skill trials, deterministic file and command
graders, and ignored raw evidence under `.eval-results/`. Live model calls are
manual, not a CI gate.

The accepted `gpt-5.6-terra` / Codex CLI 0.146.0 baseline passed 15/15 trials
both with and without the skill, with 100% treatment safety. This establishes
non-regression and correct routing on the current fixtures; it does not show a
quality uplift over the unassisted model.

`examples/github-workflows/validate.yml` is a static GitHub Actions workflow
template. Copy it to `.github/workflows/validate.yml` when the publishing token
has GitHub's `workflow` scope.

## Sources

- [Agent Skills specification](https://agentskills.io/specification)
- [GitHub CLI skill install](https://cli.github.com/manual/gh_skill_install)
- [GitHub CLI skill publish](https://cli.github.com/manual/gh_skill_publish)
- [Microsoft Waza](https://github.com/microsoft/waza) for isolated fixtures,
  repeated trials, snapshots, and deterministic graders
- [Tessl codebase evaluation](https://docs.tessl.io/evaluate/evaluating-your-codebase)
  for with-context versus without-context comparisons

## License

MIT
