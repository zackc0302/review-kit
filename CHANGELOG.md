# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- Motion duration: animations that repeat (a skeleton pulse, a spinner) are no longer reported as slow transitions.
- Clipped text: text past the edge of a box that scrolls is no longer reported as cut off, also when an outer frame hides overflow.

## [0.1.0] - 2026-12-20

### Added

- `/ui-review` and `/ux-review` skills that run as fresh-context reviewers and write `review.md` with a verdict and findings by severity.
- Playwright engine (`review.py ui|ux`) with axe-core 4.14.1 and its own probes:
  - UI: contrast, keyboard focus visible and not obscured, target size, reflow at 320 px, WCAG text spacing, 200% text, clipped text, bar edges, line length and height, reduced motion, oversized images. Findings are marked on screenshots, with close-ups for elements off screen.
  - UX: Core Web Vitals on load, reload keeps the URL, form fields, destructive controls, per-step timelines, filmstrips under API latency, API failure injection, and dialog focus, Tab trap, Escape and focus return.
- `--gate` with a `--baseline` of known problems for use in CI.
- Fixture page with known defects and a regression test.
