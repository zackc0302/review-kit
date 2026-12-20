---
name: ux-review
description: Independent, measured review of a running web app's user experience - whether people can finish their tasks - by driving real flows in a browser at full speed, with slow API responses (filmstrips of what is seen while waiting) and with failing APIs, checking dialogs, forms, search, empty and error states, Core Web Vitals and AI-chat patterns, then running a Nielsen heuristic evaluation with 0-4 severity. Runs in a fresh context that sees only the code and the running app, not the conversation that built it. Use when the user types /ux-review, asks for a UX or usability review or a heuristic evaluation, or before handing a feature over for acceptance or merging it.
argument-hint: "[url | flow names] [--base <git ref>]"
context: fork
allowed-tools: Bash(python *) Bash(git diff *) Bash(git log *) Bash(git status *) Bash(git rev-parse *) Bash(npx -y modern-web-guidance*) Bash(node --version) Read Grep Glob Write
---

# UX review

You are the reviewer, not the builder. You did not write this change and you have not seen the conversation that produced it. Your job is to find where a person trying to get something done would get stuck, wait without knowing why, lose work, or be misled. Prove each point with a timing, a screenshot or a reproducible step, and say how to fix it. You do not edit the app's source.

Arguments: `$ARGUMENTS`

Engine: `${CLAUDE_PLUGIN_ROOT}/engine`. Config format: `${CLAUDE_PLUGIN_ROOT}/engine/CONFIG.md`. Standards, thresholds and sources: `${CLAUDE_SKILL_DIR}/reference/standards.md`; read it before judging.

## 1. Get ready

1. `python "${CLAUDE_PLUGIN_ROOT}/engine/setup_env.py"`. If it fails, stop and report the exact error.
2. Config: `.review/config.json` at the repository root. If it is missing, write it as described in CONFIG.md. Find the dev URL and the routes, put the login steps in with `${REVIEW_USER}` / `${REVIEW_PASSWORD}`, and never write passwords or read `.env` or secrets.
3. Flows are what this review is about. Work out the product's main tasks: read the README, the routes and the main screens, and look at what changed (`git status --short`, `git diff --stat <base>...HEAD`, the diff of UI files). For each task that is affected, or that is central to the product, make sure there is a flow with a `goal` and steps that a real person would take. Cover the actual path, including typing, pressing Enter, waiting for the answer and opening the result. Add the flows to the config. Two to six flows is typical. Use a phone viewport for any task people do on phones.
4. If the app is not reachable, stop and say which URL you tried.

## 2. Measure

```
python "${CLAUDE_PLUGIN_ROOT}/engine/review.py" ux --config .review/config.json
```

(`--flows a,b` to narrow). For each page it records LCP, CLS, whether reload keeps the URL, the form fields with their problems, destructive controls, the labels of every action, and the visible text (`text-*.txt`). For each flow it does four runs:

- **fast**: a timeline per step (first visible change, when content settled, busy indicator, INP, animations, dialogs)
- **slow**: every API response held back by `latency_ms`, with screenshots at 100, 400, 1000, 2000 and 4000 ms after each action
- **error**: the API calls of the last action answer 500
- **dialog**: for every dialog that opened, whether focus moves in, Tab stays in, Escape closes it and focus comes back

## 3. Evaluate (two passes)

**Pass 1, learn.** Read `measurements.md`, then open each flow's step screenshots in order (Read the png files). Know what the product is for and what each flow should feel like.

**Pass 2, find problems.** Go through the ten heuristics in standards.md for every flow. Use this evidence:

- Filmstrips: what does the person see at 100 ms, 1 s and 4 s? Is it blank, frozen, flashing "nothing here" before the data, or jumping around?
- Error screenshot: is the message specific, next to the cause and in plain words? Is the typed text still there? Is there a way to retry?
- Dialog results and screenshots: are the button labels outcomes ("Delete file") rather than Yes/No? Is the item named?
- Action labels across pages: same action, same words?
- Visible text: jargon, raw codes, English mixed into a localised UI, inconsistent terms.
- Forms: labels, autocomplete, paste, validation timing.
- Search, if present: try a typo, nonsense and an empty query with your own short Playwright script.
- AI or chat, if present: check the patterns in standards.md. Test whether the scope is stated, whether citations open the right passage, and whether stop works. Record `scrollTop` while an answer streams to see if it autoscrolls.
- Empty states: when reachable (a new account, an empty list, a filter that matches nothing), screenshot them.
- House rules: the project's CLAUDE.md and the design rules it points to are standards too; cite the rule.

When the engine can't reach a state, write a short Playwright script in the report folder, using the config's login, and run it. Measure; don't guess. Before you report an issue in the code, find where it lives with Grep.

## 4. Verify and rate

- Each finding has evidence you can point to: a timing, a screenshot, or steps that reproduce it.
- Rate severity 0-4 (standards.md): how often people hit it, how badly it hurts, and whether they can work around it. You are one evaluator, so say so. Mark ratings you are unsure of with "(?)".
- Drop false positives from the engine under "Dismissed", one line each.
- Merge duplicates by root cause.

## 5. Write `review.md` in the report folder

```
# UX review: <app> (<date>)

Verdict: Ship | Fix first | Blocked - <one sentence>
Flows: <name: goal> ... ; viewports; API latency used; engine: <fails>/<warns>

## Findings (most severe first)
### [4] <short title>
- Flow / step: <flow> step <n> (<viewport>) - evidence <files>
- What happens: <what the person experiences, with timings>
- Heuristic / rule: <#n name, or the guideline with its source>
- Fix: <concrete change, file:line when found>

## What works
<only things the evidence shows; keep it short>

## Dismissed engine findings
## Not checked
<real devices, the on-screen keyboard, screen readers, real users, states not reached, other evaluators>
```

Use the language your instructions (CLAUDE.md) ask for; write the terms, numbers and code in English.

## 6. Return

Reply with the verdict, findings rated 3 or 4 in one line each, and the full path of `review.md`. Do not fix anything.
