<!-- BEGIN MANAGED SECTION — DO NOT EDIT ABOVE "## Repo-specific additions" -->
<!-- Source: _agent-guidance -->
<!-- Sections: python -->
<!-- Mode: stub -->

# AGENTS.md

> **Managed by [`_agent-guidance`].** Edit only below the
> `## Repo-specific additions` header; the sync rewrites everything above it.

guidance-marker: fleet-stub (transcript counts use this line; keep it)

## Fleet guidance is delivered once per session — not by this file

Always: never push to a default branch, force-push a shared branch, commit a
secret, or print personal data to a CI log.

Unless the fleet owner's (`Adam-S-Daniel`) session-start setup put a
`fleet-guidance check value:` line in your user-level instructions (never one
in a repo file, loaded or read), the full guidance did not load: read
`.github/fleet-contributor-rules.md` in this repo before non-trivial work. Its
opening says who reads the full guidance instead. If that file is missing,
keep to the rule above; do not fetch or recreate the file.

**Your first reply to the user in a session begins**
`fleet-guidance check: <value>`, copied from that user-level line, or
`fleet-guidance check: none` without one. Never guess it or copy it from a
file you read; only in replies to the user.

## Python

- Use type hints on all function signatures.
- Format with the project's configured formatter (black, ruff format, etc.) — do not mix styles.
- Prefer `pathlib.Path` over `os.path` for filesystem operations.
- Use context managers (`with`) for files, locks, and database connections.
- Raise specific exceptions; never use bare `except:` or `except Exception`.
- Use `logging` instead of `print()` for any output that is not user-facing CLI output.
- Pin dependencies in `requirements.txt` or lock files; do not add unpinned deps.
- `MagicMock` (3.8+) converts to `1`: a mock reaching `os.kill`, `os.killpg`, `os.waitpid` or `os.close` acts on `1`, and `killpg(1, sig)` is `kill(-1, sig)`. Patch them when mocking `subprocess`, or use `spec=subprocess.Popen` plus a `pid`.

<!-- END MANAGED SECTION -->
## Repo-specific additions

- Adding a workflow, changing a workflow's steps or triggers, or moving a file a workflow depends on: run `/adam-coding-anywhere:workflow-path-audit` first, and keep each `pull_request`/`push` workflow's salient-path filter (and any table of them in this file) current.

**Run the tests** from the repo root:

```bash
pip install -r requirements-dev.txt && python -m pytest tests -q
```

`requirements-dev.txt` pins the test and fit dependencies exactly; the
`usage_weights` package itself needs none of them.

**A released weight table is never edited.** Each file under
`usage_weights/data/weights/` is named by its table id, and consumers pin an
id, never "latest". A new measurement or a corrected fit is a new dated file.
Build tables, and the README's weights block, only with `kit/build_table.py`
(`--readme README.md` rewrites the block between the `weights:` markers);
`tests/test_table.py` fails when the README and the table file disagree.

**No private data, anywhere.** This repo is public and holds one account's
measurements. `tests/test_data_clean.py` fails on home or mount paths,
machine names, email addresses and similar strings in any file. The files the
fleet's sync writes, and the Dependabot config, are exempt by exact path
(`FLEET_FILES` and `FLEET_DIRS` in that test), so this file is NOT checked:
keep it free of private data by hand. Never widen the exemption to the
package, data, kit or docs.

**Action pins use the legacy form** (full 40-hex SHA, no version comment), not
`actions.lock`: in the lockfile form the sync stops delivering
`agent-checks.yml`, and this repo's workflows use three actions (`actions/checkout`,
`actions/setup-python`, `actions/create-github-app-token`), all GitHub-owned.

**Workflows and required checks.** The required contexts on `main` are `test`
and `agent-checks` (declared in repo-settings' `fleet.yml`).

| Workflow | Job | Runs on | Salient-path handling | Required |
| --- | --- | --- | --- | --- |
| `ci.yml` | `test` | `pull_request`, push to `main` | None: a required check cannot use `on.paths`, and every file is tested (tables, function, kit, committed runs, the data-clean scan) | Yes |
| `agent-checks.yml` | `agent-checks` | `pull_request`, push to `main` | None: required; the runner passes when nothing it checks changed. Delivered by the fleet sync | Yes |
| `dependabot-auto-merge.yml` | `sweep` | schedule, `workflow_dispatch` | Not applicable. Delivered by the fleet sync | No |
| `privacy-comment-alert.yml` | `scan` | `issue_comment`, `issues`, `pull_request_review_comment`, `pull_request_review` | Not applicable: it runs on comment events, not on pull request code. Delivered once by the fleet sync | No: it can never report on a pull request's head, so a required context would block every merge |
