---
name: issue
description: Take a GitHub issue of guimauve from reading to pull request — branch, plan, code, checks, commits, PR. Use when the user types /issue <number>.
argument-hint: <issue-number>
disable-model-invocation: true
---

# Work on issue #$ARGUMENTS

Follow these steps in order. Stop at the two **PAUSE** points and wait for the user's answer.

## 1. Read the issue

```
gh issue view $ARGUMENTS --comments
```

If `gh` is missing or not logged in, ask the user to paste the issue text and go on.
Note the labels, the **Component** field (it gives the commit scope: Editor → `editor`,
Driver — VNC → `driver/vnc`, …), the acceptance criteria and any linked issue or PR.
If the issue has no acceptance criteria, propose some in the plan at step 3. If the issue is closed, or
already has an open PR (`gh pr list --search "$ARGUMENTS"`), tell the user and ask before going on.

## 2. Create the branch

Pick the type from the labels, else from what the issue asks:

| Label | Branch | Main commit type |
|---|---|---|
| `bug` | `fix/` | `fix` |
| `enhancement` | `feat/` | `feat` |
| `documentation` | `docs/` | `docs` |
| `refactor` | `refactor/` | `refactor` |
| `internal` only | from the content | |

Name: `<type>/$ARGUMENTS-<short-kebab-name>`, 2 to 4 words, e.g. `fix/72-pikvm-vnc`.

1. `git status`: if tracked files are modified, stop and ask the user whether to commit or stash
   them. Untracked files (local scripts such as `t_*.py`, `vnc.py`) can stay.
2. `git fetch origin` then `git switch -c <branch> origin/main`, then `git branch --unset-upstream`
   so that the first push sets the right upstream.

## 3. Explore, then plan — PAUSE

Read the code the issue touches and its tests (`tests/` mirrors `src/guimauve/`). Do not edit yet.

Present a short plan:
- what changes, in which files;
- the tests to add or change;
- the commits you expect (one per logical change);
- open questions, risks, anything the issue leaves unclear.

**Wait for the user's approval before writing code.** Adjust the plan if they ask.

## 4. Implement

- Follow the existing style of the module; keep the change to what the issue asks.
- Add or update tests for every behaviour change. A bug fix gets a test that fails without it.
- Update the docs (README, docstrings) when the public API or the behaviour changes.

## 5. Check like the CI

Run until everything passes:

```
uv run ruff check src
uv run ruff format src
uv run mypy src
uv run pytest
```

Run the tests of the touched area first (`uv run pytest tests/<area>`), the whole suite at the end.
The CI runs on Windows and Ubuntu, Python 3.11 to 3.13. If a test fails for a reason unrelated to
the change (environment, display, timing), say so instead of hiding it; do not skip or loosen a
test to make it pass.

## 6. Commit

Conventional Commits, one short line: `<type>(<scope>): <description>`, in the imperative, lowercase.
The only exception is the `BREAKING CHANGE:` footer below.

- Types: `feat`, `fix`, `refactor`, `chore`, `docs`, `test` only.
- Breaking change (public API removed, renamed or behaving differently): add `!` before the
  colon, e.g. `feat(controller)!: rename wait to wait_for`, and a `BREAKING CHANGE: <what the
  user must change>` footer when the line alone does not say it. Flag it in the plan at step 3.
- Scope: the area touched, as in the history: `editor`, `controller`, `driver/vnc`,
  `driver/local`, `detection`, `gui`, `models`, `recorder`, `storage`, `utils`, `checks`, `cli`, `ci`, `deps`.
- One commit per logical change; tests may go with the change they cover.
- Never add a co-author trailer or any mention of Claude.
- A `commit-msg` hook checks the format; if it refuses a commit, fix the message, never bypass
  it with `--no-verify`.

## 7. Push and open the PR — PAUSE

Show the user the commits (`git log --oneline origin/main..HEAD`) and the PR title and body you
will use. **Wait for their go-ahead**, then:

```
git push -u origin <branch>
gh pr create --base main --title "<type>(<scope>): <description>" --body-file <file>
```

Fill the body from `.github/pull_request_template.md`, with `Closes #$ARGUMENTS`. Write the body
to a temporary file rather than inline, so quotes and newlines survive the shell.
Do not mention Claude in the body. Give the user the PR link at the end.
