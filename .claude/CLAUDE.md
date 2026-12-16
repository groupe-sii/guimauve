# Guimauve — Claude Code Context

## Branching Strategy

| Pattern | Purpose |
|---|---|
| `main` | Stable — never commit directly |
| `feat/<issue-id>-<name>` | New features |
| `fix/<issue-id>-<name>` | Bug fixes |
| `refactor/<issue-id>-<name>` | Code improvement, no behavior change |
| `docs/<name>` | Documentation |
| `chore/<name>` | Maintenance, CI |
| `test/<name>` | Adding or updating tests |

Omit `<issue-id>-` if no GitHub issue exists.

---

## Commit Messages

Strict [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<scope>): <description>`

Types: `feat`, `fix`, `refactor`, `chore`, `docs`, `test`

Breaking change: `!` before the colon, plus a `BREAKING CHANGE: <...>` footer if it needs explaining.

Examples:
```
feat(detection): add pHash-based detector
fix(driver/vnc): correct middle mouse button mapping
refactor(controller): extract the menu search
feat(controller)!: rename wait to wait_for
chore(deps): upgrade easyocr to 1.7
```

Do not put Claude as a contributor in commits message
