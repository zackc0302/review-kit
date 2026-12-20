# UI standards: thresholds and where they come from

Checked against the sources on 2026-12-20. "Engine" marks what `review.py ui` measures; the rest is judged from screenshots and code.

## Status of the standards

- WCAG 2.2 (Recommendation 2023-10-05, edition with errata 2024-12-12) is current. 4.1.1 Parsing is obsolete. It is also ISO/IEC 40500:2025. https://www.w3.org/TR/WCAG22/
- WCAG 3 is a Working Draft (2026-09-10) with "several years of work" left; its contrast method is "yet to be determined". Keep the WCAG 2 contrast ratio; APCA at most as extra information. https://www.w3.org/TR/wcag-3.0/
- Lighthouse 13 removed its font-size audit, so small text is checked here. https://developer.chrome.com/docs/lighthouse/seo/font-size

## WCAG 2.2 AA, visual criteria

| SC | Rule | How it is checked |
|---|---|---|
| 1.4.3 Contrast | Text 4.5:1; large text (24px, or 18.66px bold) 3:1. Ratio (L1+0.05)/(L2+0.05). | Engine `contrast`: computed colour over composited backgrounds, opacity included; placeholders too. Text over images or gradients is skipped: judge from the screenshot. |
| 1.4.11 Non-text contrast | 3:1 for what identifies a control or its state: input borders when the border is the only cue, icons that are the control, check marks, focus rings. A text button needs no border. | Judge from screenshots and CSS tokens; compute the ratio from the CSS colours, not anti-aliased pixels. |
| 1.4.4 Resize text | 200% text without loss. | Engine `text-200` (root font-size 200%). |
| 1.4.10 Reflow | 320 CSS px wide with no sideways scrolling. Tables, maps, diagrams, video are exempt; toolbars must still show. | Engine `reflow` at 320x256 and at each viewport. |
| 1.4.12 Text spacing | line-height 1.5, paragraph spacing 2em, letter 0.12em, word 0.16em without clipping or overlap. | Engine `text-spacing`. |
| 2.4.7 Focus visible | Keyboard focus is visible. | Engine `focus-visible`: Tab through, compare outline/box-shadow/background/border/pseudo-elements focused vs not. |
| 2.4.11 Focus not obscured | The focused control is not entirely hidden by sticky bars, banners, non-modal dialogs. Fix with `scroll-padding`. | Engine `focus-obscured`: five points inside the focused box, all covered = fail. |
| 2.5.8 Target size | 24x24 CSS px, or a 24px circle on its centre touches no other target. Inline links exempt. 2.5.5 (AAA) asks 44x44. | Engine `target-size` (fail) and `touch-target` (warn under 44 on touch viewports). |
| 2.3.3 Animation from interactions (AAA) and reduced motion | Motion from interaction can be turned off; under `prefers-reduced-motion: reduce` replace movement with fades. | Engine `reduced-motion`: animations still looping with reduce set. Check transitions in code. |
| 1.4.1 Use of colour | Colour is not the only cue (links in text need underline or another cue). | Judge from screenshots. |

Sources: the Understanding pages linked from https://www.w3.org/WAI/WCAG22/Understanding/ (non-text-contrast, reflow, text-spacing, focus-not-obscured-minimum, target-size-minimum, focus-appearance).

## Touch targets

- WCAG AA floor 24px (fail), 44px on touch screens (warn), 48px is the Android/Material recommendation. https://developer.android.com/guide/topics/ui/accessibility/apps
- Apple HIG: 44x44 pt default on iOS, 28x28 minimum. https://developer.apple.com/design/human-interface-guidelines/accessibility

## Motion

- Material 3 durations: short 50-200 ms, medium 250-400, long 450-600, extra-long 700-1000. Easing: standard cubic-bezier(0.2,0,0,1); decelerate for entering, accelerate for exiting. Duration grows with distance and area. https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md
- NN/g: most UI animation 100-500 ms; simple feedback about 100 ms; a modal 200-300 ms; at 500 ms it "feels like a real drag". Exit a little shorter than entry. https://www.nngroup.com/articles/animation-duration/
- Apple: brief, precise feedback motion; avoid motion on frequent interactions; make it optional. https://developer.apple.com/design/human-interface-guidelines/motion
- Reduced motion: replace scaling and panning with fades, end in the final state, no more than three flashes a second. https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion
- View Transitions (same-document) are Baseline since 2025-10-14: their animations must respect reduced motion too. https://web.dev/blog/same-document-view-transitions-are-now-baseline-newly-available

Flag: UI motion over 500 ms, exits longer than entries, linear easing on movement, and anything that still moves with reduce set.

## Typography

Material 3 type scale (size/line-height px): body 16/24, 14/20, 12/16; label 14/20, 12/16, 11/16; title 22/28, 16/24, 14/20; headline 32/40, 28/36, 24/32; display 57/64, 45/52, 36/44. https://github.com/material-components/material-web/blob/main/tokens/versions/v0_192/_md-sys-typescale.scss

- Running text line-height about 1.5 (engine `line-height` warns under 1.4).
- Line length up to 80 characters, 40 for CJK (WCAG 1.4.8, AAA). Engine `line-length`.
- No text under 12px (engine `small-text`); Apple's floor is 11pt.
- Use rem for font sizes; don't give fixed heights to elements that hold text (Chrome modern-web-guidance, typography). A fixed height with `line-height: 1` and `overflow: hidden` cuts descenders (g, j, p, q, y): engine `clipped-text`.
- More than about six distinct font sizes on one page suggests no scale: count them from the code or the screenshot.

## Spacing, alignment, layout

- 8 px grid for layout and components, 4 px for icons, type and small parts. https://developer.android.com/design/ui/mobile/guides/layout-and-content/grids-and-units
- Compact window margins 16 dp; content and actions align with the margins; like elements have equal spacing. https://developer.android.com/design/ui/mobile/guides/layout-and-content/content-structure
- Window classes: compact under 600, medium 600-839, expanded 840-1199, large 1200-1599, extra-large 1600 and up. https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes
- Bars: the first and last thing drawn in a header or footer sit the same distance from the two edges (engine `bar-edges`). Fixed bars on phones should not take more than about a quarter of the height (engine `persistent-bars`; Chrome guidance "keep persistent bars compact").
- Look for near-miss alignment: left edges 1-3 px apart in the same column, icons not centred on their text, mixed radii, uneven gaps between like items.

## Colour and dark theme

- Dark surfaces are dark grey, not black; higher elevation is lighter. https://github.com/material-components/material-components-android/blob/master/docs/theming/Dark.md
- Apple: 4.5:1 minimum, aim for 7:1 for small text in dark mode; test both appearances. https://developer.apple.com/design/human-interface-guidelines/dark-mode
- Pair `prefers-color-scheme` with the `color-scheme` property; support Forced Colors (don't carry borders or state only in box-shadow or background-image). Chrome modern-web-guidance, color.
- Run the review in every theme the app has (config `themes`).

## Visual stability

- CLS good at 0.1 or less, poor above 0.25 (p75). Give images and video width/height or aspect-ratio; reserve space for late content; animate transform, not top/left. https://web.dev/articles/cls, https://web.dev/articles/optimize-cls
- Opening a menu or dialog should not move anything outside it.

## Forms and controls (visual side)

- Every control shows hover, press and keyboard focus differently; never remove the focus outline without a 3:1 replacement. Chrome modern-web-guidance, natural-interactions.
- Icon-only buttons have an accessible name (axe `button-name`).
- Popovers open from their trigger.

## Severity (for the written review)

- **Blocker**: fails a WCAG AA criterion on a main task, content cut off or unreadable, something unusable on phones.
- **High**: fails AA elsewhere, or a visual bug a user will notice at once (misalignment of main structure, broken dark theme, motion over 500 ms on frequent actions).
- **Medium**: inconsistency, off-grid spacing, weak hierarchy, AAA misses on main text.
- **Nitpick**: taste, with the reason.
