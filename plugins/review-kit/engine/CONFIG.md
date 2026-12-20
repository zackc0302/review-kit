# .review/config.json

One file per project, at the repository root, read by both reviews. Passwords never go in it: `${NAME}` is replaced by the environment variable `NAME`.

```json
{
  "base_url": "http://localhost:5173",
  "login": {
    "path": "/login",
    "steps": [
      { "fill": "input[name=username]", "value": "${REVIEW_USER}" },
      { "fill": "input[type=password]", "value": "${REVIEW_PASSWORD}" },
      { "click": "button[type=submit]" }
    ],
    "expect": "nav"
  },
  "viewports": [
    { "name": "desktop", "width": 1440, "height": 900 },
    { "name": "phone", "width": 390, "height": 844, "touch": true }
  ],
  "themes": [
    { "name": "light" },
    { "name": "dark", "script": "document.documentElement.dataset.theme = 'dark'" }
  ],
  "pages": [
    { "name": "home", "path": "/" },
    { "name": "search-open", "path": "/", "steps": [{ "press": "Control+k" }] }
  ],
  "api_pattern": "**/api/**",
  "latency_ms": 1500,
  "flows": [
    {
      "name": "ask",
      "goal": "Ask a question and read the answer with its sources",
      "start": "/",
      "region": "main",
      "viewports": ["desktop", "phone"],
      "steps": [
        { "fill": "textarea", "value": "What is the warranty period?" },
        { "press": "Enter", "observe_ms": 8000 },
        { "expect": "text=Sources" }
      ]
    }
  ],
  "gate_ignore": ["bar-edges"]
}
```

## Keys

| key | meaning | default |
|---|---|---|
| `base_url` | where the app runs | required |
| `login` | steps run once; the signed-in state is reused by every page and flow | none |
| `viewports` | `name`, `width`, `height`, `touch` (phone emulation), `scale` | desktop 1440x900 and phone 390x844 |
| `themes` | each runs the UI pass again after its `script` | one, as loaded |
| `emulate_color_scheme` | also run with `prefers-color-scheme` light and dark | false |
| `pages` | `name`, `path`, optional `steps` to reach a state (an open dialog, a filled form), optional `viewports` (names) when the state exists only on some | `/` |
| `api_pattern` | which requests the UX review slows down or fails (Playwright glob) | `**/api/**` |
| `latency_ms` | delay added to every API response in the slow pass; above 1 s a busy state must show | 1500 |
| `flows` | tasks for the UX review: `name`, `goal`, `start`, `steps`, optional `region` (where the result appears), `viewports`, `latency_ms`, `error_check: false`, `error_from_step` | none |
| `gate_ignore` | checks that don't fail `--gate` | none |
| `locale`, `timeout_ms`, `settle_ms`, `reports_dir` | browser locale, step timeout, wait after load, where reports go | |

## Steps

`goto`, `click`, `tap`, `hover`, `fill` + `value`, `type` (keyboard), `press` (e.g. `Enter`, `Control+k`), `wait` (ms), `expect` (wait until visible), `eval` (script), `theme`.
Selectors are Playwright selectors: CSS, `text=...`, `role=button[name="Send"]`.

A step that clicks, taps or presses is timed (timeline, filmstrip, error injection). Add `"measure": false` to skip it, `"measure": true` to time a fill, and `"observe_ms"` to watch longer (streaming answers).

## Reports

`.review/reports/<time>-ui|ux/`: `measurements.md` (what the engine measured), `findings.json`, screenshots, and the `review.md` the skill writes. Add `.review/reports/` to `.gitignore`.
