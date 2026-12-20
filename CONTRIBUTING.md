# Contributing

Thanks for helping. Bug reports, false positives and new checks are all welcome.

## Reporting

- **A wrong finding** (the engine flags something that is fine, or misses something that is wrong): open a "False positive or missed problem" issue. If you can, include `findings.json` or the row from `measurements.md`, plus the screenshot and a minimal HTML page that reproduces it.
- **A bug in the skills or the engine**: open a bug report with the command you ran, the output and your OS, Python and Playwright versions.
- **A security problem**: don't open an issue. See [SECURITY.md](SECURITY.md).

## Development setup

```
git clone https://github.com/zackc0302/review-kit
cd review-kit
python -m pip install -r plugins/review-kit/engine/requirements.txt
python -m playwright install chromium
python tests/run_fixture.py
```

To try your working copy in Claude Code, add it as a local marketplace:

```
/plugin marketplace add /path/to/review-kit
/plugin install review-kit@review-kit
```

Validate the manifests with `claude plugin validate .` and `claude plugin validate plugins/review-kit`.

## Layout

| Path | What it is |
|---|---|
| `plugins/review-kit/skills/*/SKILL.md` | the reviewer's instructions (run with `context: fork`) |
| `plugins/review-kit/skills/*/reference/standards.md` | thresholds and their sources |
| `plugins/review-kit/engine/review.py` | command-line entry point |
| `plugins/review-kit/engine/ui.py`, `ux.py` | the passes each review runs |
| `plugins/review-kit/engine/probes/*.js` | code injected into the page to measure |
| `plugins/review-kit/engine/vendor/` | axe-core, unmodified |
| `tests/fixture/` | a page with known defects; `tests/run_fixture.py` checks every one is found |

## Adding or changing a check

1. Measure, don't guess. A check reports a number and the threshold it breaks, and cites where the threshold comes from in `standards.md`. Open the source yourself. A search snippet is not a source.
2. Use `fail` only when a stated threshold is broken. Anything that needs a human to look is `warn`.
3. Add the defect to `tests/fixture/index.html` (and a flow to `tests/fixture/config.json` if needed), add the check name to `EXPECT` in `tests/run_fixture.py`, and make sure the test passes.
4. Run the change against at least one real app too. Fixture pages miss the false positives that real layouts produce, such as apps that scroll inside a fixed frame or dialogs that close when something outside them is clicked.

## Pull requests

- One change per pull request, with the reason in the description.
- Commit messages: `type: subject` in English, where type is one of `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `chore`, `revert` (build and CI changes are `chore`).
- Update `CHANGELOG.md` under "Unreleased", and the README or `CONFIG.md` when behaviour or configuration changes.
- Keep code comments to the places where the code can't explain itself.

By contributing you agree that your contribution is licensed under the MIT License, and that you follow the [Code of Conduct](CODE_OF_CONDUCT.md).
