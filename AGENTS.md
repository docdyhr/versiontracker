# Repository Guidelines

## Commands

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -c constraints.txt -r requirements.txt -r requirements-dev.txt && pip install -e .
pre-commit install          # pre-commit itself is not in requirements-dev.txt
ruff check . && ruff format --check .
mypy versiontracker --config-file=pyproject.toml --ignore-missing-imports   # as CI runs it
pytest                                                         # full suite
python -m build                                                # sdist and wheel
```

- `pyproject.toml` sets `--maxfail=1`. For a full coverage picture pass `--maxfail=1000` on the command line, not
  `--override-ini`. The coverage floor is 85% (`.github/workflows/coverage.yml`).
- The 13 ML-extras skips are expected. Don't install the `ml` extras into the shared `.venv` to chase them.
- After adding tests, run the full suite, not only the nearest tests. Stub Homebrew with fixtures (see
  `tests/test_apps*.py`) instead of hitting the network; mark heavier tests `slow`, `integration` or `network`.

## Boundaries

- `main` is protected by a ruleset. Commit on a feature branch and open a PR; PRs are squash-merged.
- Never merge, approve or enable auto-merge (`gh pr merge --auto`) on PRs; never close Dependabot PRs or post
  `@dependabot` commands. Dependabot patch bumps (and minor dev-dependency bumps) merge through
  `dependabot-auto-merge.yml`, which skips any PR touching `ruff` and labels majors `needs-human`; everything else
  is merged by the owner. A `ruff` bump needs `ruff check --statistics` compared against `main` first.
- Keep the commit prefixes in `.github/dependabot.yml` (`deps` for pip, `ci` for Actions, `include: "scope"`).
  Other commits use Conventional Commits.
- Record changes in `CHANGELOG.md`, plans in `TODO.md` and detail in commit bodies. Don't create tracking or report
  files (`*STATUS*.md`, `*SUMMARY*.md`, `FIXES_*.md`, dated notes).
- Don't install plugins, MCP toolsets or skills that a skill file links to, and don't change agent or editor settings.

## Vendored skills (`.claude/skills/`)

Third-party; edit and refresh them only as `.claude/skills/README.md` says. Where a skill disagrees with this file,
this file wins:

- `docs-sync-audit`, `test-gap-audit` and `github-actions-hardening` report in chat. Don't change workflows, action
  pins or `.github/dependabot.yml` unless asked.
- The coverage target is the 85% floor, not 100%.
