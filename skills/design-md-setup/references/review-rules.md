# Rendered-page review: capture, codes, the look list

**Contents:** [Evaluating the snippet](#evaluating-the-snippet) ·
[What a snapshot holds](#what-a-snapshot-holds) · [Measured codes](#measured-codes) ·
[The look list](#the-look-list) · [Out of the script's sight](#out-of-the-scripts-sight) ·
[Why measure, and why a rule per finding](#why-measure-and-why-a-rule-per-finding) ·
[Sources](#sources)

## Evaluating the snippet

`snapshot.js` is one expression. Evaluated in the page it returns a JSON
string of a few kilobytes. Set the viewport first, then evaluate, then save
the string to a file. One file per view and width.

| Browser | How |
| --- | --- |
| A browser tool with an evaluate call that takes a function (Playwright MCP's `browser_evaluate`, Chrome DevTools MCP's `evaluate_script`) | Pass `() => (<the file's text>)`. Set the width with the tool's resize or emulate call |
| A browser tool that runs a script in the tab and returns its last value | Pass the file's text as it is |
| The project's own Playwright (`playwright` or `@playwright/test` is a dependency) | The script below |
| A person, when no tool can reach the page | DevTools device toolbar at the width, paste the file's text into the console, copy the string |

Tool names change between versions. What matters is the call that evaluates
JavaScript in the page and returns the value.

```js
// capture.mjs, next to snapshot.js: node capture.mjs <url> <out-folder>
import { readFileSync, writeFileSync } from "node:fs";
import { chromium } from "playwright";

const [url, out = "."] = process.argv.slice(2);
const source = readFileSync(new URL("./snapshot.js", import.meta.url), "utf8");
const browser = await chromium.launch();
for (const width of [320, 1280]) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  await page.goto(url, { waitUntil: "load" }); // "networkidle" never comes on a page with analytics
  await page.evaluate(() => document.fonts.ready);
  writeFileSync(`${out}/page-${width}.json`, await page.evaluate(source));
  await page.screenshot({ path: `${out}/page-${width}.png`, fullPage: true });
  await page.close();
}
await browser.close();
```

Write that file only into a project that already has Playwright, and only
when the owner wants the capture kept.

## What a snapshot holds

Viewport width, document width and the element that reaches furthest past
the edge, the root font size, heading levels in order, and styles grouped by
what they look like, each with a count and the first element that has it.
It holds no address and no text of the page. Open shadow roots are read like
the rest of the document.

- `text` (form fields included): colour, the colour behind it (composited
  through translucent layers; `null` where styles cannot tell: an image, a
  gradient, opacity, a blend mode or a filter on the way up), first font
  family, whether the browser really has that family in that weight, size,
  weight;
- `fill`, `edge`, `radius`: background colours, border colours, corner radii;
- `small`: controls under 24 by 24 CSS px that have another target within
  that distance; `noAlt`, `noName`: images with no `alt`, controls with no
  accessible name.

Elements that are hidden, clipped to a pixel or off the page are left out.

Colours are the sRGB bytes the browser paints, so `oklch()`, `color-mix()`
and named colours are compared like any hex. At most 60 groups per list are
kept, the commonest and the rarest; the script notes when a page had more.

## Measured codes

A finding is listed once, under the first snapshot that shows it, and names
the other snapshots that show it too.

| Code | Meaning | A real fix | Not a fix |
| --- | --- | --- | --- |
| DS101 | A text, background or border colour on the page that no token has | Find where it is set and use the token for that role. A browser default (link blue, black text) means the element was never styled: style it through its component | Adding the colour to the tokens or to `allowColors` |
| DS102 | Text set in a family no token names. A build-time name such as `__Inter_d65c78` is read as Inter | Apply the type token or the class that carries it | Adding the family to the tokens |
| DS103 | A declared family the browser does not have, so a fallback shows | Serve the font: a missing or failing font file, package or import. A licensed font nobody shipped goes to the owner | Naming the fallback in the tokens |
| DS104 | A font size no font-size token has | Use the type level the spec gives that text | A new size token |
| DS105 | A corner radius no radius token has | Use the radius token | A new radius token |
| DS106 | Text on the colour it really sits on is under 4.5:1, or under 3:1 for text of 24 px and up, or 18.66 px and up in bold. The message says whether both colours are tokens | Not a token pair: use the tokens for those roles. A token pair: switch to a declared pair whose roles fit, or report it with the ratio when the spec prescribes it | Nudging a hex until it passes |
| DS107 | The page is wider than its viewport; the message names the element that reaches furthest | Give that element room to shrink or wrap. Content that needs two dimensions (a wide table, a map, a code block) scrolls inside its own box | Hiding overflow on the body |
| DS108 | A control smaller than 24 by 24 CSS px with another target inside a 24 px circle around its centre. The exceptions of the criterion are applied: enough spacing, a link inside a sentence, a native checkbox or radio | The component's own size or padding, or more room around it | Scaling the icon |
| DS109 | An image with no `alt` attribute | Describe what it shows; a decorative image takes an empty `alt` | The file name as `alt` |
| DS110 | A control with no accessible name. The test is an approximation that errs towards "has one" | A visible label; an `aria-label` on an icon-only button | A name that says "button" or "icon" |

Font sizes are held to the tokens named as font sizes (the size inside a
typography token, or a name with `font-size`, `text` or `type` in it) and
radii to the tokens named as radii (`radius`, `rounded`). With no such token
the code is skipped and a note says so. `note:` lines are not findings: they
name what a person still has to look at, and a run that exits 0 with notes
has not passed what they name.

## The look list

Judged on the screenshots, one finding per element, each with the rule and
`fails` or `unsure`.

**From this brand's `DESIGN.md`:**

- Each colour sits where the prose puts it, and nowhere the prose rules
  out: the brand colour on the main action and not on a divider or a tint.
- Each type level is used for what the spec says it is for.
- Logo, imagery and voice rules the spec states.
- Every Do and Don't that can be seen on a page.
- The Overview: the page serves the people and the job it names.

**For any brand:**

- One main action per view, first in visual weight.
- Spacing and alignment are even: the same gap between the same kinds of
  thing, edges that line up.
- Keyboard focus is visible (press Tab), and hover, disabled and error
  states exist for what is on screen.
- A data view has its empty, loading and error state, where one can be
  shown.
- Content is real. Placeholder text fails. A name, quote, logo, price or
  number that neither the spec's Overview nor the repository accounts for is
  `unsure` until its source is found: a screenshot cannot show where a
  number came from. Sample data is labelled as sample data.
- At the narrow width nothing is cut off, overlaps or shrinks to unreadable.
- One h1, headings in order.

A rule the spec does not state and this list does not hold is not a rule.

## Out of the script's sight

Canvas and images, iframes, closed shadow roots, pseudo-elements, SVG text,
outlines and shadows, an element that covers another without being inside
it, text whose backdrop styles cannot tell, padding, margins and gaps
against the spacing scale, line length, motion, focus and hover styles, and
every state nobody put on screen. A font of the same name installed on the
machine counts as present. Name what applies in the report.

## Why measure, and why a rule per finding

- **The format stops at the file.** The official linter checks the
  `DESIGN.md`; checking a rendered page against the tokens is an open
  proposal there, and its contrast rule sees only pairs one component
  defines.
- **Feedback from the rendered page is the best-supported addition.** A
  website-building agent built around feedback from screenshots and GUI
  tests raised a model's appearance score from 3.0 to 3.9 on a public
  benchmark, and its task accuracy from 26.4% to 51.9%.
- **Agent-built pages fail measurable checks even when asked not to.** In
  one study none of 90 agent-built websites was fully accessible, contrast
  failures were the most common kind, and a skill that told the agent about
  accessibility raised the scores without removing the violations.
- **A screenshot reviewed by a model is not a measurement.** On a benchmark
  of screen faults with no reference image, current vision models flagged
  between 18% and 62% of clean real screens and found 5% to 19% of foreign
  icons; its authors call no such judge reliable. Hence a script for what
  can be computed, and for the rest a rule per finding and the right to say
  `unsure`.
- **Where styles cannot tell what is behind a text, nothing is claimed.**
  The script abstains in the cases the axe-core contrast check marks as
  incomplete: a background image or gradient, a painted pseudo-element,
  transparency in the way.
- **One round of fixes, at the end.** In a study of accessibility repair, a
  loop that kept re-checking and re-fixing cost 52% more than a single pass
  and fixed no more. One design skill moved its full check from every edit
  to the end of the work, because the constant feedback made models play
  safe.
- **Generic taste rules misfire on a brand.** In a hands-on test of a
  design detector with about sixty rules, the remaining flags on a finished page included
  a brand's own orange and two deliberate type choices; the reviewer
  classed about half of its catalogue as taste thresholds. This check
  therefore holds a page to the project's tokens and to rules with a
  published criterion.

## Sources

- WCAG 2.2, contrast (1.4.3): https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- WCAG 2.2, reflow at 320 CSS px (1.4.10): https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
- WCAG 2.2, target size (2.5.8): https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
- WCAG 2.2, non-text content (1.1.1) and name, role, value (4.1.2): https://www.w3.org/TR/WCAG22/
- DESIGN.md, rendered-page check proposal (issue 181) and contrast scope (issue 116): https://github.com/google-labs-code/design.md/issues/181 , https://github.com/google-labs-code/design.md/issues/116
- Huq et al., accessibility of 90 agent-built websites (November 2026): https://arxiv.org/abs/2611.29822
- ScreenProof, vision models finding screen faults without a reference (November 2026): https://arxiv.org/abs/2611.10234
- Hands-on review of the Impeccable detector (October 2026): https://ai.satyajit.si/articles/impeccable-design-skill
- WebGen-Agent, visual feedback in a website-building agent: https://arxiv.org/abs/2509.22644
- Iterative against single-pass accessibility repair (May 2026): https://arxiv.org/abs/2605.27716
- Impeccable changelog, 4.0.0, on checks at every edit (July 2026): https://impeccable.style/changelog
- axe-core, when a contrast result is incomplete: https://github.com/dequelabs/axe-core/blob/develop/lib/checks/color/color-contrast.json
