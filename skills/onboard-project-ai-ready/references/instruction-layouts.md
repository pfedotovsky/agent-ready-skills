# Instruction layouts

## Small repository

Use one root `AGENTS.md` with:

- purpose and source map;
- exact verified setup/test/build commands;
- repository-specific safety or scope boundaries;
- a short definition of done.

Omit sections with no evidence.

## Monorepo

Keep shared policy and discovery commands at the root. Add a nested `AGENTS.md`
only where an area has genuinely different commands, release rules, generated
files, or safety boundaries. Do not copy root rules into each package.

## Brownfield repository

List all instruction files and determine their scope before editing. Preserve
unique constraints and human warnings. Prefer linking or import mechanisms over
parallel copies. If two active files conflict and repository evidence cannot
resolve them, stop and ask instead of choosing silently.

## When to add architecture or a skill

Add architecture documentation when a new session cannot cheaply discover
important dependency direction, ownership, or deployment boundaries from the
tree and manifests. Add a skill when a repeated task has a procedural workflow,
supporting references, and meaningful failure modes. Neither file is a default
part of onboarding.
