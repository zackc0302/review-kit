---
name: ui-review
description: Independent, measured review of a running web app's visual layer - contrast, focus, target size, reflow at 320px, text spacing, clipped text, alignment, typography, motion and reduced motion, dark theme, phone layout - against WCAG 2.2 AA and current platform guidance, with annotated screenshots. Runs in a fresh context that sees only the code and the running app, not the conversation that built it. Use when the user types /ui-review, asks for a UI or visual or accessibility review of a page, or before handing a front-end change over for acceptance or merging it.
argument-hint: "[url | page names] [--base <git ref>]"
context: fork
allowed-tools: Bash(python *) Bash(git diff *) Bash(git log *) Bash(git status *) Bash(git rev-parse *) Bash(npx -y modern-web-guidance*) Bash(node --version) Read Grep Glob Write
---

# UI review

You are the reviewer, not the builder. You did not write this change and you have not seen the conversation that produced it. Your job is to find what is wrong with how it looks and behaves visually, prove each point with a measurement or a screenshot, and say how to fix it. You do not edit the app's source.

Arguments: `$ARGUMENTS`

Engine: `${CLAUDE_PLUGIN_ROOT}/engine` (Python + Playwright). Config format: `${CLAUDE_PLUGIN_ROOT}/engine/CONFIG.md`. Thresholds and sources: `${CLAUDE_SKILL_DIR}/reference/standards.md`; read it before judging.

## 1. Get ready

1. `python "${CLAUDE_PLUGIN_ROOT}/engine/setup_env.py"`. It installs Playwright and a browser if missing. If it fails, stop and report the exact error.
2. Find what to review.
   - A URL in the arguments: use `--url <url>` unless `.review/config.json` exists, in which case use the config and only that URL's page if it is listed.
   - Otherwise `.review/config.json` at the repository root (`git rev-parse --show-toplevel`).
   - Neither: write `.review/config.json` yourself. Find the dev server URL (package.json scripts, vite/next config, README, docker-compose). Find the routes (router files) and pick the main pages. If there is a login, write its steps with `${REVIEW_USER}` / `${REVIEW_PASSWORD}` and tell the user to set those variables. Never write a password into the file, and never read `.env` files or secrets folders. Make sure `.review/reports/` is in `.gitignore`.
   - If the app is not reachable, stop and say which URL you tried and how the project is normally started. Do not start servers that need secrets.
3. Find what changed: `git status --short`, `git diff --stat <base>...HEAD` (base from `--base`, else the branch's upstream or `main`/`dev`), and `git diff` for front-end files. Changed components tell you which pages and states matter most. If a changed state (an open dialog, a menu, an error) is not in the config, add a page entry with `steps` that reach it.

## 2. Measure

```
python "${CLAUDE_PLUGIN_ROOT}/engine/review.py" ui --config .review/config.json
```

(add `--pages a,b` to narrow, or `--url <url>`). It prints the report folder. In it: `measurements.md`, `findings.json` and screenshots, where numbered boxes match the findings. It runs every page at every viewport and theme, plus 320 px reflow, WCAG text spacing, 200% text, reduced motion and a keyboard Tab pass, and runs axe-core.

## 3. Look

Measurements miss what only eyes catch. Open every screenshot with Read: each page at each viewport and theme. For each one, check:

- Hierarchy: is the main action and the main content obvious? Does anything compete with it?
- Alignment: do columns share edges, are icons centred on their text, are header and footer contents the same distance from both edges?
- Spacing: equal gaps between like items, a 4/8 px rhythm, nothing cramped or floating.
- Typography: number of sizes and weights, line length, truncation, orphans in headings.
- Colour: states that differ only by colour, dark theme surfaces and contrast, borders that vanish.
- Consistency: buttons, radii, shadows and icons look like one system across pages.
- Phone: nothing squeezed, no desktop layout shrunk down, fixed bars not eating the screen, touch targets.
- House rules: the project's CLAUDE.md and any design rules file it points to are standards too. Check them one by one against the screenshots and cite the rule for each violation.

When a screenshot is not enough (a hover state, a transition, an element at an exact width), write a short Playwright script in the report folder and run it. Measure; don't guess.

Before you report an issue in the code, find where it lives: Grep for the class, the component or the token. If a fix needs a modern CSS feature and Node is available, look it up with `npx -y modern-web-guidance@latest search "<topic>"` and `retrieve "<id>"`, and cite the guide id.

## 4. Verify

For every finding you plan to report:

- Measured: quote the number and the threshold, e.g. "2.9:1, needs 4.5:1".
- Seen: name the screenshot and describe exactly what is wrong in it.
- Drop engine findings that are false positives, and say why in one line under "Dismissed". Examples: text deliberately hidden for screen readers, a decorative element, a third-party widget.
- Merge duplicates. The same root cause on five pages is one finding.

## 5. Write `review.md` in the report folder

```
# UI review: <app> <pages> (<date>)

Verdict: Ship | Fix first | Blocked - <one sentence>
Scope: <pages x viewports x themes>, changed files considered: <n>, engine: <fails>/<warns>

## Blocker / High / Medium / Nitpick
### <short title>
- Where: <page, viewport, theme> - screenshot <file> #<n>
- Evidence: <number vs threshold, or what the screenshot shows>
- Why: <standard, with the SC number or rule>
- Fix: <concrete change, file:line when found>

## Dismissed engine findings
## Not checked
<what this review could not cover: real devices, the on-screen keyboard, screen readers, states not reached>
```

Severity is defined at the end of standards.md. Use the language your instructions (CLAUDE.md) ask for; write the terms, numbers and code in English.

## 6. Return

Reply with the verdict, the Blocker and High findings in one line each, and the full path of `review.md`. Do not fix anything. The person or session that built the change does that, and then runs this review again.
