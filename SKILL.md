---
name: git-authoring
description: >-
  Use for Git and GitHub authoring in this repository: commit messages,
  file selection for commits, branching and history operations, pull-request
  content and reviews, release notes, and explicitly requested GitHub actions.
  Activate whenever the user asks about staged changes, committing, pushing,
  pull requests, releases, rebasing, cherry-picking, reverting, conflicts,
  stashes, tags, or recovery of Git history.
license: MIT
compatibility: >-
  Requires git and a Git repository. GitHub CLI (gh) is optional for local
  Git tasks and is required only for the skill's GitHub CLI review workflow.
metadata:
  based_on: https://github.com/n-shadloo/git-authoring
  adaptation: TabFlow-Suspend project copy
allowed-tools: Bash(git:*) Bash(gh:*) Read
---

# Git Authoring

Use the repository's real Git state to produce accurate commit messages, pull-request content, release notes, and repository-operation commands. Read the actual diff and history; never infer intent from filenames alone.

This is a project adaptation of [n-shadloo/git-authoring](https://github.com/n-shadloo/git-authoring). The upstream skill is broader and may be updated independently. This file keeps the core workflow and safety boundaries in one self-contained project skill.

## Operating Rules

- Choose the mode that matches the user's request. Do not combine modes with different execution permissions.
- Read-only is the default. Inspect Git state and provide commands or Markdown; do not execute mutations unless the user explicitly asks you to perform the named action.
- A request for a commit message is not permission to stage or commit. A request for PR text is not permission to open a PR. Approval of a proposed command is not permission to execute it.
- Never run `git add`, `git commit`, `git push`, `gh pr create`, `gh pr merge`, or `gh pr review` unless the user has explicitly asked you to carry out that operation.
- Even when authorized to act, perform only the actions the user named. Do not infer a request to publish a release, merge a PR, or force-push.
- Never use `git commit --no-verify`, bypass hooks, disable hooks, or remove a hook to make an operation succeed. Stop and report hook failures.
- Do not set or override `user.name`, `user.email`, or commit author identity. Never pass `--author` or temporary `git -c user.*` overrides.
- Add no `Co-authored-by`, `Signed-off-by`, `Reviewed-by`, AI attribution, or agent attribution by default. Add attribution only when the user explicitly asks for it in the current conversation or a standing project instruction requires it.
- Never invent issue numbers, branch names, release versions, contributor identities, test results, or reasons for a change.

## Select a Mode

Use exactly one mode for each request:

1. **Commit message for staged changes — default.** Inspect the staged diff and recent history, then provide an exact commit command. Do not stage anything.
2. **Choose files to stage — on request.** Inspect staged and unstaged diffs, group work by intent, and provide exact `git add` commands plus the commit command. Leave execution to the user.
3. **Pull-request title and description — on request.** Compare the current branch with its actual base and produce a reviewer-oriented title and Markdown description. Do not open the PR unless asked.
4. **Autonomous Git/GitHub work — explicit request only.** Stage, commit, push, open a PR, submit a review, or merge only when the user clearly asks for the specific operation. A release tag or publication requires a separate explicit request.
5. **Release notes — on request.** Determine the real range since the previous release and write notes from changes that actually landed. Do not tag or publish.
6. **Incoming pull-request review — on request.** Inspect the diff, checks, and existing discussion. Separate blocking defects from suggestions, draft the review, and submit it only when asked.
7. **Repository operations — on request.** For branches, rebases, squashes, cherry-picks, reverts, resets, stashes, worktrees, conflicts, and recovery, inspect the real state and present a safe command sequence. Execute only under an explicit autonomous request.

If execution intent is ambiguous, stay read-only. Ask for clarification only when the requested action cannot be determined safely.

## Commit Workflow

For a staged-change commit request, gather context with read-only commands:

```sh
git branch --show-current
git status --short
git diff --staged --stat
git diff --staged
git log --oneline -15
```

`git diff --staged` is the source of truth. Read the hunks and determine what changed and why. Use recent history to identify the repository's existing commit convention. Prefer Conventional Commits unless the repository consistently uses another convention.

If nothing is staged, say so and stop. Do not run `git add -A` or silently stage the working tree. If changes are unrelated, propose separate commits rather than combining them.

### Conventional Commit Format

Use:

```text
type(scope): imperative subject

Optional body explaining context, motivation, trade-offs, or compatibility impact.

Optional issue or breaking-change footer.
```

Choose a type that reflects the actual change (`feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `build`, `ci`, `chore`, or `revert`). Use a scope only when it accurately describes the affected area. Relevant TabFlow scopes include `cli`, `session`, `expression`, `tabs`, `heaps`, `benchmark`, `submission`, and `docs`; use another scope when it is more accurate.

Keep the subject imperative, specific, and concise (ideally 50 characters or fewer, never more than 72); do not end it with a period. Include a body only when it records information a reader cannot recover from the diff: the problem trigger, a non-obvious decision and rejected alternative, an unexpected consequence, migration/compatibility impact, or a reference supplied by the user. Do not restate the subject, list files, narrate obvious code changes, or add generic claims such as "improves maintainability".

Mark breaking changes with `!` and/or a `BREAKING CHANGE:` footer. Add an issue reference only when the user supplied it or the branch/context makes the association unambiguous. Never add attribution trailers by inference.

Present the exact command using a quoted heredoc:

```sh
git commit -F - <<'COMMIT_MSG'
fix(heaps): preserve tab indices after removal
COMMIT_MSG
```

Do not execute the command in this mode.

## Selecting Files

When asked to choose files for a commit:

1. Inspect `git status --short`, `git diff --stat`, `git diff`, and `git diff --staged` when applicable.
2. Read the changes, then select one coherent logical unit. Do not stage all files simply because they are modified.
3. If one file contains unrelated changes, recommend `git add -p <path>` where appropriate.
4. Present specific staging commands and a commit command. Do not execute them in this mode, even after the user accepts the grouping.

## Pull Requests

When asked to draft a PR:

1. Identify the base branch from `origin/HEAD` when available; otherwise check the actual `origin/main`, `origin/master`, and local fallback branches. State which base was used.
2. Read the commits and diff against the merge base:

   ```sh
   git log <base>..HEAD --oneline
   git diff <base>...HEAD --stat
   git diff <base>...HEAD
   ```
3. Write a specific title and a concise Markdown description. Include only useful sections such as Summary, What changed, Testing, and Breaking changes.
4. Ground every claim in the diff, commit history, checks, or information supplied by the user. Say when a check was not run.
5. Open the PR only when explicitly asked.

## Release Notes

When asked for release notes, establish the version range from the most recent relevant tag or release. Read the actual commits in that range and group user-visible changes by effect rather than listing commit subjects mechanically. Match the repository's existing release-note style when one exists. Draft the note only; do not create a tag or publish unless separately asked.

## Pull-Request Reviews and Comments

When asked to review a PR, inspect its complete diff, relevant tests/checks, and existing discussion before deciding what matters. Prioritize correctness, data loss, regressions, security, and compatibility. Each finding should identify the location, explain the impact, and suggest a concrete fix. Distinguish a merge-blocking issue from a non-blocking suggestion. Do not invent findings to fill a quota.

Drafting a review or comment is not permission to submit it. Submit a review, post a GitHub comment, approve, request changes, or merge only when the user explicitly requests that action. Do not post unsolicited comments on issues or pull requests.

## Repository Operations

Before recommending or executing a history-changing command, inspect the current branch, working tree, upstream, and relevant commits. Explain destructive or history-rewriting effects before execution. Prefer reversible operations where possible. Never force-push or discard uncommitted work without the user's explicit instruction. Do not resolve a conflict by blindly choosing `ours` or `theirs`; inspect both sides and preserve the intended behavior.

## Skill Maintenance

This repository keeps a project-specific adaptation of the upstream `n-shadloo/git-authoring` skill. Keep this file focused on Git and GitHub authoring; application architecture, Python conventions, and source-comment rules belong in the repository's root `AGENTS.md`.

Revisit and update this skill when a Git workflow or its safety boundary changes, such as commit conventions, staging rules, branch/history procedures, pull-request review, release handling, or authorization requirements. Do not change it for ordinary application-code edits. Preserve the project-specific scopes, verification guidance, and permission boundaries. When an upstream change is relevant, compare the affected guidance with the upstream source before adapting it; do not overwrite local project guidance or claim synchronization without checking.

## Proof and Reporting

After any explicitly authorized mutation, verify the resulting state rather than relying only on the command's exit status. For a commit, inspect:

```sh
git log -1 --format=full
git status
```

For a push or PR action, verify the remote/PR state using the available Git or GitHub interface. Report what actually succeeded, include relevant identifiers or URLs when available, and state what remains incomplete. Never claim that an operation completed without evidence.

For this project, run the applicable checks in the root `AGENTS.md` after code changes. For changes to heap or session behavior, run both example fixtures under both heap backends and the deterministic benchmark when practical.
