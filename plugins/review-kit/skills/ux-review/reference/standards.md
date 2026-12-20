# UX standards: what to check and where it comes from

Checked against the sources on 2026-12-20. "Engine" marks what `review.py ux` measures; the rest is judged by walking the flows, reading screenshots, filmstrips and code.

## Nielsen's 10 heuristics, as checks

https://www.nngroup.com/articles/ten-usability-heuristics/ (wording refreshed 2020, reviewed 2024)

1. **Visibility of system status**: something visible changes within 0.1 s of every action; a wait over 1 s shows that work is happening; over 10 s shows progress and a way to stop. Engine: `slow-feedback`, `no-busy-state`, filmstrips.
2. **Match with the real world**: no internal jargon, field names, enum values or raw error codes in the UI. Read `text-*.txt`.
3. **User control and freedom**: cancel, back, stop on every dialog, wizard and generation; browser Back works; every page has its own URL that survives reload. Engine: `reload-url`.
4. **Consistency and standards**: the same action has the same label, icon and place everywhere. Compare "action labels" across pages in measurements.md.
5. **Error prevention**: destructive actions confirmed or undoable; bad input prevented before submit. Engine lists destructive controls.
6. **Recognition rather than recall**: options visible, recent items shown, nothing to retype from another page.
7. **Flexibility and efficiency**: shortcuts (Enter to send, Ctrl/Cmd+K, Esc to close) without hiding the basic path.
8. **Aesthetic and minimalist design**: nothing rarely needed competes with the main task.
9. **Recognise, diagnose, recover from errors**: plain language, specific, with a fix, next to the cause, and the person's input kept. Engine: `silent-error`, `input-lost` and the error screenshot.
10. **Help and documentation**: reachable in context and task-focused.

## Response time

- 0.1 s feels instant; 1 s keeps the flow (above it show busy); 10 s keeps attention (above it percent done, expected time and a way to interrupt). https://www.nngroup.com/articles/response-times-3-important-limits/
- Under about 1 s: no indicator but an immediate reaction. 2-10 s: spinner for a module, skeleton for a full page. 10 s and up: progress bar and stop. No static "Loading..." text, no "don't click again". https://www.nngroup.com/articles/progress-indicators/, https://www.nngroup.com/articles/skeleton-screens/
- The 400 ms "Doherty threshold" has no primary source that could be opened; treat it as a soft target only.

## Core Web Vitals (75th percentile, mobile and desktop separately)

| | good | needs improvement | poor |
|---|---|---|---|
| LCP | 2.5 s or less | to 4.0 s | over 4.0 s |
| INP | 200 ms or less | to 500 ms | over 500 ms |
| CLS | 0.1 or less | to 0.25 | over 0.25 |

INP replaced FID on 2024-03-12. Shifts within 500 ms of input don't count toward CLS. Lab numbers from the engine are indicative only. https://web.dev/articles/vitals, https://web.dev/articles/lcp, https://web.dev/articles/inp, https://web.dev/articles/cls

## States

- **Empty**: never a blank container; don't show "no records" while still loading; say what the area is for and give the action that fills it. Look at the slow-latency filmstrip for an empty message flashing before data. https://www.nngroup.com/articles/empty-state-interface-design/
- **Error**: next to its source, more than colour, severity-appropriate (inline or toast for minor, modal only for blocking), plain words, no blame, the remedy, input kept. https://www.nngroup.com/articles/error-message-guidelines/
- **Destructive**: confirm only what is serious or irreversible; name the item; buttons say the outcome ("Delete file" / "Keep file"), no default Yes; prefer undo. https://www.nngroup.com/articles/confirmation-dialog/

## Forms and sign-in

- Visible label above the field; a placeholder is never the label. `autocomplete` for known purposes (WCAG 1.3.5). `spellcheck=false` for names, emails, IDs. `inputmode="numeric"` instead of `type=number`. https://design-system.service.gov.uk/components/text-input/
- Passwords: hidden with a Show toggle; `current-password` / `new-password`; paste allowed; no maxlength; no confirm field; a failed sign-in doesn't say which part was wrong. https://design-system.service.gov.uk/components/password-input/
- Blocking paste or password managers fails WCAG 2.2 SC 3.3.8 (AA). https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html
- Validation timing differs between sources: NN/g validates a field once it is finished, never while typing (https://www.nngroup.com/articles/errors-forms-design-guidelines/); GOV.UK validates on submit with an error summary that takes focus (https://design-system.service.gov.uk/patterns/validation/). Report which one the app uses and whether it is consistent. Avoid generic "This field is required".
- Engine: `form` findings (label, autocomplete, type=number, maxlength, paste).

## Search

- A visible box on every page; search everything by default; if the scope is narrowed, say so and offer one click to widen. https://www.nngroup.com/articles/search-visible-and-simple/
- Enter searches what was typed, not a suggestion; results show date and type; placeholder says what can be searched. https://www.nngroup.com/articles/intranet-search/
- No results: say so, restate the query and keep it editable, offer a next step, no dead end. https://www.nngroup.com/articles/search-no-results-serp/
- Highlight the matched text in suggestions. https://www.nngroup.com/articles/site-search-suggestions/
- Try a typo, a synonym, nonsense and an empty query.

## Dialogs

- Use for critical warnings, input needed to continue, short tasks; not for content the decision depends on, frequent actions or a pop-up on arrival. https://www.nngroup.com/articles/modal-nonmodal-dialog/
- Focus moves in on open (least destructive button for destructive dialogs); Tab stays inside; Esc closes; focus returns to the trigger; `role=dialog`, `aria-modal=true`, accessible name. https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/
- Engine: `dialog-focus`, `dialog-trap`, `dialog-escape`, `dialog-return-focus`, `dialog-aria`, `dialog-motion`.

## AI and chat

Microsoft's 18 guidelines for human-AI interaction (https://www.microsoft.com/en-us/haxtoolkit/library/):
initially (1) say what it can do, (2) how well; during use (3) time services to context, (4) show relevant information, (5) social norms, (6) avoid bias; when wrong (7) easy to invoke, (8) easy to dismiss, (9) easy to correct, (10) narrow scope when unsure, (11) explain why; over time (12) remember recent interactions, (13) learn from behaviour, (14) adapt cautiously, (15) granular feedback, (16) say what actions will do, (17) global controls, (18) announce changes.

- PAIR: aim for calibrated trust; say which sources were used; show confidence only if it changes decisions; failures explain the limit and give a way forward; feedback next to the output. https://pair.withgoogle.com/chapter/explainability-trust/, https://pair.withgoogle.com/chapter/errors-failing/
- NN/g 2024-2026: label icon controls; after an answer offer copy, regenerate, edit, feedback and follow-ups (https://www.nngroup.com/articles/prompt-controls-genai/); suggestions relevant to context, follow-ups under the answer (https://www.nngroup.com/articles/prompt-suggestions/); citations stand apart from the text, sit next to the claim, link to the passage, and are labelled with the document title (https://www.nngroup.com/articles/explainable-ai/); state the bot's scope first, clickable suggested questions, **don't autoscroll to the end of a streaming answer** (https://www.nngroup.com/articles/ai-chatbots-design-guidelines/); lead with the answer, short paragraphs, say what it can't do in the first sentence (https://www.nngroup.com/articles/less-chat-more-answer/).
- Test: in-scope, out-of-scope and ambiguous questions; time to first token and to completion; stop works; `scrollTop` during streaming; each citation opens the right passage.

## Mobile

- Targets 24 px minimum (WCAG 2.5.8), 44 px for important controls. https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- Since Chrome 108 the on-screen keyboard resizes only the visual viewport, so fixed composers can end up under it; `interactive-widget` in the viewport meta changes that. Playwright shows no keyboard: check on a device. https://developer.chrome.com/blog/viewport-resize-behavior
- `dvh`/`svh` instead of `100vh` (https://web.dev/blog/viewport-units); pad fixed bottom bars with `env(safe-area-inset-bottom)`.
- Long content: the composer and fixed action bars stay on screen and only the list scrolls.

## Running the evaluation and rating severity

- Two passes: first to learn the product, second to find problems. One issue per entry, with the screenshot. https://www.nngroup.com/articles/how-to-conduct-a-heuristic-evaluation/
- Severity 0-4 (frequency, impact, persistence): 0 not a problem, 1 cosmetic, 2 minor, 3 major, 4 catastrophe (fix before release). One evaluator's ratings are unreliable; NN/g averages three. https://www.nngroup.com/articles/how-to-rate-the-severity-of-usability-problems/
