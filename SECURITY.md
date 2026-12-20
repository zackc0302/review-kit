# Security policy

## Reporting a vulnerability

Report it privately through GitHub: on the repository's **Security** tab choose **Report a vulnerability**. Don't open a public issue. You can expect a first reply within a week.

## Supported versions

Only the latest release gets fixes.

## What the tools touch

- The engine drives a real browser against the URLs in your config and, during the UX review, makes requests the app would make (clicks, form fills, searches). Run it against development or staging sites, not production data you can't afford to change.
- Sign-in steps read credentials from environment variables (`${NAME}` in `.review/config.json`). Don't put passwords in the config file. The browser's signed-in state is saved in the report folder only while the review runs, then deleted.
- Reports (`.review/reports/`) contain screenshots and visible page text. They can include whatever data the pages show, so keep them out of version control (`.gitignore`) and treat them like the data itself.
- `npx -y modern-web-guidance@latest` is fetched from npm when the reviewer looks up fix guidance.
