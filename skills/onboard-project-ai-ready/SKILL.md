---
name: onboard-project-ai-ready
description: Inspect an existing or new repository and make its agent setup accurate, compact, and verifiable. Use when the user asks to onboard a project for coding agents, create or repair AGENTS.md, make a repository AI-ready, or validate agent instructions. Do not trigger for ordinary feature work, bug fixes, code review, or unrelated documentation edits.
license: MIT
---

# Onboard Project AI-Ready

Build the smallest repository-specific setup that lets a new coding-agent
session act safely and run the real project checks. Evidence from the repository
outranks generic best practices.

## 1. Inspect before proposing files

Run the bundled inventory first:

```bash
python3 <skill-dir>/scripts/inspect_repo.py --root . --format markdown
```

Then read every discovered agent instruction file that applies to the root or
the area being onboarded. Inspect the primary README, build manifests, task
runner files, CI workflows, and the shortest relevant source/test path. Use
`references/evidence-policy.md` to resolve conflicting commands.

Do not infer a command merely from the language or framework. Do not replace an
existing instruction file until its unique constraints have been identified.

## 2. Verify commands in the real repository

Choose the smallest useful command set a fresh session needs:

- one setup/install command only when the repository actually requires it;
- one fast test or smoke command;
- build, lint, typecheck, or integration commands only when they are part of the
  normal change contract;
- scoped commands for monorepo areas when root commands are too broad.

Run every command before writing it into persistent instructions. Prefer the
same entry points CI and maintainers use. Do not install missing dependencies or
change external state unless the user requested that work. If a command fails,
record the exact boundary and either fix it within scope or leave it out of the
verified command list; never convert an unexecuted guess into an instruction.

## 3. Design the smallest instruction map

Reconcile the setup using `references/instruction-layouts.md`:

- Root `AGENTS.md` is a short router and safety contract, not a project wiki.
- Preserve valid existing rules. Remove duplication only when the surviving
  source is explicit and links are updated.
- Put area-specific rules in nested `AGENTS.md` only when different commands or
  constraints actually apply there.
- Add `docs/architecture.md` only when non-obvious boundaries, ownership, or
  dependency direction cannot be discovered cheaply from the tree.
- Add a project skill only for a repeated, procedural task that benefits from
  progressive disclosure. A normal command or one-off workflow does not need a
  skill.
- Prefer one shared `AGENTS.md`. Add tool compatibility files only when a used
  tool requires them; import or point to the shared source rather than copying
  its contents.

Never create a generic decision log, changelog, status ledger, memory file, or
aspirational command. Never document secrets, personal paths, internal URLs, or
machine-specific state.

Use `templates/AGENTS.md` as a shape, not as text to copy mechanically. Delete
unused sections and replace every placeholder with repository evidence.

## 4. Implement and check

Make the smallest coherent patch, then run:

```bash
python3 <skill-dir>/scripts/check_agent_setup.py --root .
```

Run the documented project commands once more if instruction edits changed
their spelling, scope, or working directory. Review the diff for overwritten
brownfield rules, duplicate sources of truth, placeholders, and unrelated
files.

## 5. Report evidence

Finish with:

- files created, changed, or deliberately retained;
- commands executed and their exit status;
- existing rules preserved or reconciled;
- unresolved failures, missing dependencies, or choices that require the user;
- optional improvements deliberately omitted because evidence was insufficient.

Do not call the project agent-ready when a documented command was not executed
or a relevant existing instruction conflict remains unresolved.
