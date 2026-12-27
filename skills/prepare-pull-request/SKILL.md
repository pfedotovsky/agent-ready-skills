---
name: prepare-pull-request
description: Draft a pull request title and description from the full diff, update an existing PR's text, or open a PR when asked. Also applies to merge requests. Skip routine commits, code review, and merging.
license: MIT
---

# Prepare a pull request

Write for a reviewer who has the diff and no chat history. They should be able
to tell what problem the change solves, which behavior to inspect, and what
evidence supports it.

## Identify the request

- **Draft text.** Return the requested text in chat. Leave the working tree,
  index, branches and remote untouched. A draft PR on the host is a separate
  action that publishes the branch and description.
- **Edit an existing PR.** Change only the requested fields. A body edit
  preserves the title, branch, code and review state. Keep relevant author
  notes, checked items, issue links and automation markers.
- **Open a PR.** Check the target repository, base, head and any PR already
  open for that pair. Resolve a conflicting target or duplicate before writing.
  Honor the requested draft or ready state. Merge or enable auto-merge only
  with separate authorization.

Read applicable project instructions and the PR template. Use the language
requested by the user, then the project's convention, then the user's language.

## Establish what reviewers will see

Start with the user's goal and any relevant issue. Inspect the complete change
against the intended base, including earlier commits and follow-up fixes.

- For an existing PR, use the host's current diff and description. Check for
  omitted files or truncated patches. If needed, reproduce the host's comparison
  locally with the exact base and head revisions. Exclude unpushed work.
- For a local branch, check the branch, upstream and working state. In Git,
  verify the base ref is current and use `git diff <base>...HEAD` for the
  commits since the merge base. Inspect staged, unstaged and untracked work
  separately. Include pending changes in a proposal only when they belong to
  the requested scope. Label any difference between that proposal and the
  current branch.

Group changes by the behavior they affect. Trace each group to the goal.
If you find unrelated commits or cannot verify the scope, explain the gap
and resolve it before publishing. You can still draft text for the verified
portion and flag what remains unchecked.

## Write the title and body

Name the overall outcome in the title. Fit the following into the project's
template, or use these headings in the chosen language. Keep small PRs short.

1. **Context** — Who uses the feature or maintains the code? How did it work?
2. **Problem or goal** — Give a concrete failure or describe the missing
   capability. Include the impact and a known reproduction when useful.
3. **Changes** — Explain what happens now in each affected scenario. Point out
   contracts, trade-offs or compatibility changes a reviewer should inspect.
4. **Verification** — Report checks actually run, their results and material
   gaps. For a UI, identify the route and state. For an evaluation, identify
   the sample. Distinguish local results from pending or failed CI.

For example, if a PR adds resumable uploads and the last commit fixes a retry
counter, the title should still describe resuming an interrupted upload. Explain
how retries affect progress in the body.

Read the title and opening together. Can a reviewer explain the entire PR from
them? Check each claim against the diff or test evidence, then check the diff
for meaningful changes missing from the text. Remove stale claims on updates.
Include only information appropriate for the repository's audience.

## Apply the requested action

For a new PR, stage only the intended changes. Review the entire index before
committing. If it contains unrelated work, preserve it and keep it out of the
commit. Run the project's relevant checks on the intended changes. Reuse
results only when the code and environment still match. Keep required reviews
and CI in place. Commit and push only within the authorized scope.

Before writing remotely, recheck the head and any text being replaced. If
either changed, reconcile the new content first. Use the host's native tools
and preserve Markdown line breaks. With GitHub CLI, pass the body through
`--body-file` and set `--title` separately only when needed. After an ambiguous
failure, read the remote state before retrying.

Read back the PR. Verify the requested fields, target, head and draft state.
For a new PR, compare the published files with the reviewed change. Return
the URL, what changed, and any checks or approvals still outstanding.
