# Contributing to reelspec

> **Issues are welcome; pull requests are not accepted for now.** This project is
> maintained by one person who reviews and writes every change themselves, so
> outside pull requests are closed without review. If you have a fix, describe it
> in an [issue](https://github.com/nuncaeslupus/reelspec/issues/new) (a snippet or
> diff pasted there is fine, and you will be credited if it is used). Security
> problems: see [SECURITY.md](SECURITY.md).

## Getting set up

```bash
uv sync --locked
uv run reelspec setup   # the browser; some tests also need ffmpeg on PATH, and skip without it
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest -q -n auto
```

## What a change should look like

- **Commits** follow [Conventional Commits](https://www.conventionalcommits.org):
  `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.
- **Every change comes with a test.** A new scene, field or option is covered by a
  test that fails without it; CI runs the whole suite on every push and pull request.
- **Every frame is a pure function of time.** Nothing in a scene may depend on wall
  clock, randomness without a seed, or the network, so the same storyboard always
  renders the same video.

## Releasing

Bump `version` in `pyproject.toml`, `server.json` (twice) and `uv.lock` (`uv lock`) in one
PR. When it merges and CI passes on main, `.github/workflows/release.yml` uploads to PyPI,
tags `v<version>` with a signed GitHub release (Sigstore, with build provenance), and publishes to the MCP registry. If the upload
fails, nothing is tagged: fix the cause and run the workflow by hand on main.
If a step after the upload fails, use "Re-run failed jobs" on that same run.

PyPI trusts the workflow through a trusted publisher, set once on pypi.org: owner
`nuncaeslupus`, repository `reelspec`, workflow `release.yml`, environment `pypi`.

## Secure development

- `mypy` is strict, and CodeQL scans Python, JavaScript and the workflows.
- Workflow actions are pinned to commit SHAs; OpenSSF Scorecard grades the repository.
- Report a vulnerability privately, as `SECURITY.md` describes; never in a public issue.

## Reporting a bug

Please include the storyboard (JSON or YAML), the command you ran and
`reelspec --version`. A reelspec bug is almost always reproducible from those alone.

## Licence

By contributing you agree that your contribution is licensed under the MIT
licence, the same as the rest of the project.
