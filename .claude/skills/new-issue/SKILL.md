---
name: new-issue
description: Draft a GitHub issue for guimauve from the user's description, following the repository's issue templates (bug, feature, refactor/internal), and create it with gh after the user approves. Use when the user asks to write, draft or open an issue, or types /new-issue.
argument-hint: <what the issue is about>
---

# Draft a guimauve issue

Request: $ARGUMENTS

## 1. Understand the request

- Pick the kind: **bug** (something broken), **feature** (new capability), **refactor/internal**
  (no behavior change), **documentation**.
- Look at the code it concerns, enough to name the component, the files and the functions
  involved, and to check the current behavior. Do not change any code.
- Check for duplicates: `gh issue list --state all --search "<keywords>"`. If one exists, tell
  the user and ask before going on.
- If something essential is missing (steps to reproduce, expected behavior, version), ask the
  user once, in one message, rather than inventing it.

## 2. Write the draft

Title: short, plain, no `[BUG]`/`[FEAT]` prefix, no trailing period — e.g.
`browse_menu misses the menu through a KVM`.

Body: the sections of the matching template in `.github/ISSUE_TEMPLATE/`, in the same order, each
as `### <label>` followed by its content, so the issue looks like one filed from the form:

| Kind | Template | Labels |
|---|---|---|
| bug | `bug_report.yml` | `bug` |
| feature | `feature_request.yml` | `enhancement` |
| refactor/internal | `refactor.yml` | `refactor`, `internal` |
| documentation | `feature_request.yml` sections | `documentation` |

Add `internal` to any kind that is for maintainers only (tooling, CI, internal API).

Writing rules:
- In English, like the rest of the repository.
- Facts the user gave or you checked in the code; mark guesses as such.
- Name the code concretely: `` `Controller.browse_menu` in `src/guimauve/controller.py` ``.
- Acceptance criteria: checkable points (`- [ ] ...`), including the tests expected.
- Say how big it looks (one function, one module, cross-cutting) when it helps planning.
- No mention of Claude.

## 3. Show the draft — PAUSE

Show the user the title, labels and body. **Wait for their approval**, and apply their changes.

## 4. Create the issue

Write the body to a temporary file, then:

```
gh issue create --title "<title>" --body-file <file> --label <label> [--label <label>]
```

Give the user the issue link, and remind them that `/issue <number>` starts the work on it.
