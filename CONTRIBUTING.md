# Contributing to Guimauve

Thank you for your interest in our project.

> ⚠️ **Important Notice:** This repository is primarily maintained by **SII** to facilitate collaboration and deployment with our clients. **We do not accept unsolicited external Pull Requests.** If you are an external developer and wish to propose changes, please open an issue first to discuss it with us.

---

## Reporting Issues & Feature Requests

Whether you are a client or an external user, you can help us improve by reporting bugs or suggesting features. Please use our templates:

* **Bug Report:** Something is broken or behaves unexpectedly.
* **Feature Request:** You want to see a new capability added.

*Please fill out the templates completely.*

---

## Internal Development Guidelines

*This section applies exclusively to **SII** team members and authorized contributors.*

### 1. Branching Strategy

| Branch Pattern | Purpose | Target PR |
| :--- | :--- | :--- |
| `main` | Production-ready, stable code. | *Never commit directly* |
| `feat/<issue-id>-<name>` | New features or enhancements. | `main` |
| `fix/<issue-id>-<name>` | Bug fixes. | `main` |
| `refactor/<issue-id>-<name>` | Code improvement with no behavior change. | `main` |
| `docs/<name>` | Major documentation changes. | `main` |
| `chore/<name>` | Maintenance, CI/CD, updates. | `main` |
| `test/<name>` | Adding or updating tests. | `main` |

*Note: If no GitHub issue exists for your changes, simply omit the `<issue-id>-` prefix.*
### 2. Commit Messages

We strictly enforce the [Conventional Commits](https://www.conventionalcommits.org/) specification.

**Format:** `<type>(<scope>): <description>`

* `feat`: A new feature
* `fix`: A bug fix
* `refactor`: A code change that neither fixes a bug nor adds a feature.
* `chore`: Routine tasks, dependency updates, no production code change.
* `docs`: Documentation changes only.
* `test`: Adding or updating tests, no production code change.

**Breaking changes:** add `!` before the colon, e.g. `feat(controller)!: rename wait to wait_for`.
If the commit needs more explanation, add a `BREAKING CHANGE: <what changes for the user>` footer.

Run `uv run pre-commit install` once after cloning: it installs the lint hooks and a `commit-msg`
hook that refuses messages not following this format.
