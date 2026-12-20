# review-kit

[![test](https://github.com/zackc0302/review-kit/actions/workflows/test.yml/badge.svg)](https://github.com/zackc0302/review-kit/actions/workflows/test.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

Two Claude Code skills that review a running web app the way an outside reviewer would. They measure first and then judge:

- **`/ui-review`** covers the visual layer: contrast, keyboard focus, target size, reflow at 320 px, WCAG text spacing, 200% text, clipped text, bar alignment, typography, reduced motion, dark theme and phone layout. It also runs axe-core. It reports against WCAG 2.2 AA and current platform guidance, with numbered boxes on screenshots.
- **`/ux-review`** covers whether people can finish their tasks. It drives real flows in a browser three times:
  - at full speed, recording a timeline of every step
  - with slow API responses, capturing a filmstrip of what is seen while waiting
  - with the API failing

  It also checks dialogs (focus, Tab trap, Escape, focus return), forms, Core Web Vitals and reload. It then runs a two-pass Nielsen heuristic evaluation with 0-4 severity, including the current guidance for AI and chat interfaces.

Both skills run with `context: fork`, so the reviewer starts fresh. It sees the code, the diff and the running app, but not the conversation that built the change. The builder doesn't get to check their own work. Neither skill edits the app's source.

## How a review runs

1. The skill makes sure Playwright and a browser are installed (`engine/setup_env.py`).
2. It finds or writes `.review/config.json`: the app's URL, sign-in steps, pages and flows (see [engine/CONFIG.md](plugins/review-kit/engine/CONFIG.md)). Passwords come from environment variables, never from the file.
3. The engine (`engine/review.py`) measures and writes `measurements.md`, `findings.json` and screenshots to `.review/reports/<time>-ui|ux/`.
4. The reviewer reads the measurements and looks at every screenshot. It verifies or dismisses each engine finding, looks for what measurement can't catch, finds the code responsible, and writes `review.md` with a verdict and findings by severity.

The thresholds and their sources are in `skills/*/reference/standards.md`. They were checked against WCAG 2.2, W3C Understanding documents, web.dev, NN/g, Material 3, Apple HIG, GOV.UK Design System, Microsoft HAX and Google PAIR. Fix guidance can come from Chrome's [modern-web-guidance](https://www.npmjs.com/package/modern-web-guidance) when Node is available.

## Install

Requirements: Claude Code, Python 3.9+, and Node (optional, for modern-web-guidance).

```
/plugin marketplace add zackc0302/review-kit
/plugin install review-kit@review-kit
```

Then, in a project with the app running:

```
/review-kit:ui-review                      # pages from .review/config.json
/review-kit:ui-review http://localhost:5173/settings
/review-kit:ux-review --base dev           # focus on what changed since dev
```

Third-party marketplaces don't auto-update. Run `/plugin marketplace update review-kit` to update it.

The first run installs Playwright for Python (`pip install --user playwright`) and Chromium if they are missing. If Chromium can't be installed, the installed Edge or Chrome is used.

## The engine on its own (CI)

The engine is plain Python and can run without Claude, for example as a CI gate:

```
python plugins/review-kit/engine/review.py ui --config .review/config.json --gate
python plugins/review-kit/engine/review.py ux --config .review/config.json --gate --ignore lcp,cls
```

`--gate` exits with 1 when any finding is a `fail`. `gate_ignore` in the config, or `--ignore`, leaves named checks out of the gate.

## What it does not cover

It can't check real devices or the on-screen keyboard. It doesn't test with screen readers or real users. It only reaches the states in the config, plus any the reviewer scripts on its own. Lab timings are only indicative of field data. A single automated evaluator is not three human evaluators. Every `review.md` ends with a "Not checked" section for that review.

## Tests

```
python tests/run_fixture.py
```

This serves `tests/fixture/index.html`, a page with known defects, and checks that both reviews find every one. GitHub Actions runs it on every push and pull request.

## Contributing

Bug reports, false positives and new checks are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). Report security problems privately as described in [SECURITY.md](SECURITY.md). Changes are listed in [CHANGELOG.md](CHANGELOG.md).

## License

MIT, see [LICENSE](LICENSE). `engine/vendor/axe.min.js` is axe-core by Deque Systems under MPL-2.0; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
