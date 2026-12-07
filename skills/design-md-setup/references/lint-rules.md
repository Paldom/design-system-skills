# design-system lint: rules, fixes and configuration

**Contents:** [Rules](#rules) · [How to fix each](#how-to-fix-each) ·
[Configuration](#configuration) · [Contrast](#contrast) ·
[Limits of a source scan](#limits-of-a-source-scan) ·
[When the repo already has a linter](#when-the-repo-already-has-a-linter) ·
[Evidence](#evidence) · [Sources](#sources)

## Rules

| Code | Name | Fires on |
| --- | --- | --- |
| DS001 | raw-color | A colour literal (hex, `rgb()`, `hsl()`) in source that is not a token file. The message says whether a token has exactly this value or the colour is off-palette |
| DS002 | arbitrary-value | A Tailwind arbitrary value such as `w-[7px]` or `bg-[#abcdef]`. Arbitrary variants (`data-[state=open]:`) are not flagged |
| DS003 | raw-dimension | A `px` or `rem` length in a spacing, radius or type-size declaration, in CSS or an inline style object. Off when no dimension tokens exist |
| DS004 | deprecated-component | An import or use of a component the component map marks `deprecated` |
| DS005 | unknown-token | `var(--name)` that no token source defines, where the name shares its first segment with real tokens (`--color-…` when colour tokens exist). Other unknown names are not flagged |
| DS006 | deprecated-token | A use of a token marked deprecated |
| DS007 | contrast | A declared foreground and background pair below its minimum ratio |

Exit codes: 0 clean, 1 violations, 2 the configuration could not be read or
no token source was given.

DS101 to DS110 are the same script's findings on a rendered page
(`ds_lint.py render`). They belong to the `review` stage and are listed in
`review-rules.md`, next to this file. A typography token counts for both: its
font size is a dimension token, its family a font token.

## How to fix each

| Code | Fix | Never |
| --- | --- | --- |
| DS001, same value as a token | Use the token. Prefer the semantic alias whose role fits the usage (an action colour on a button) over the primitive with the same value | Leave it because "it is the same colour anyway" |
| DS001, off-palette | Pick the token by role, from how the value is used: a border takes the border token, body text the text token. No token for that role: leave it, report it as a gap | Pick the nearest colour by eye or by distance. Add the colour to the token file |
| DS002 | Replace with the theme class when the message names one with the same value, otherwise with the nearest class of the scale, and list each such change. The utility has no themed form (a grid template): leave it and report it | Move the value into a `style` attribute |
| DS003 | Use the dimension token with exactly that value. There is none: the nearest step the scale offers, listed in the report with the old and the new value, because it moves the layout by a few pixels and the owner should see where. Two steps equally near: ask | Add a new step to the scale. Write another raw number |
| DS004 | Switch to the replacement the message names, with that component's own props | Rename the import and keep the old props |
| DS005 | Replace with an existing token whose role fits. None fits: leave it and report it; the owner decides whether the token should exist | Define the missing name in the token file |
| DS006 | Use the replacement named in the deprecation | |
| DS007 | Report it with the measured ratio. Changing a palette is the owner's decision | Nudge a colour until the number passes |

The escape to watch for in yourself is making the linter pass instead of
making the code conform: adding a token, adding an exception, widening
`exclude`, moving a raw value somewhere the scan does not look. A fix run
leaves the token files and `lint.json` exactly as it found them.

## Configuration

`design-system/lint.json`, all keys optional except that some token source
must exist:

```json
{
  "tokens": ["design-system/design.tokens.json"],
  "cssVariables": ["src/styles/theme.css"],
  "componentMap": "design-system/component-map.json",
  "include": ["src"],
  "exclude": ["src/generated"],
  "cssVarPrefix": "",
  "allowColors": [{ "value": "#1DA1F2", "reason": "third-party brand colour on a share button" }],
  "contrast": [{ "fg": "color.text", "bg": "color.surface", "min": 4.5 }]
}
```

- `tokens`: DTCG files. A token path maps to a custom property by joining it
  with hyphens (`color.text` is `--color-text`), after `cssVarPrefix`.
- `cssVariables`: stylesheets that define custom properties, including a
  Tailwind v4 `@theme` block. A `--color-NAME` theme variable also makes
  `text-NAME`, `bg-NAME` and the like known classes.
- `allowColors`: literals that are allowed to stay raw. Each needs a reason,
  and each is an owner decision. Third-party brand colours are the usual case.
- `contrast`: pairs to measure. Only pairs listed here are checked.

## Contrast

WCAG 2.2 level AA asks for 4.5:1 between text and what is behind it, and for
3:1 when the text is large (from 18 pt, or from 14 pt in bold: roughly 24px
and 18.5px). User interface components and meaningful graphics need 3:1
against adjacent colours. A logo's own lettering is exempt. Ratios are not
rounded: 4.499:1 fails 4.5:1. Set `min` to 3 for large-text and non-text
pairs.

The linter computes relative luminance as WCAG 2.2 defines it (channel
threshold 0.04045) on the resolved sRGB values. It does not composite
translucent colours and it cannot see which colours actually meet on screen:
a passing declared pair says nothing about a pair nobody declared. Measure
rendered pages with a browser tool for that.

## Limits of a source scan

Reported as they are, not hidden:

- Class names built at run time (template strings with variables) are not seen.
- Styles in CSS-in-JS template literals are scanned as text, with less context.
- A raw value inside a shared helper is flagged where it is written, not where it is used.
- Colours in other colour spaces than sRGB in token files are skipped.
- It cannot tell that a token is the *wrong* token for a role. Review still matters.
- Over-reports: a `#123` in prose or an `href="#fad"` reads as a colour, and a
  bare number under a spacing key in a non-style object (a chart config, a
  spacing multiplier) reads as pixels. Check a finding before fixing it.
- Named colours, `oklch()`, `color-mix()`, lengths inside `calc()` and styles
  set through component props are not seen.

Most of this list is what the `review` stage sees instead, because it reads
what the browser painted. Say what was not covered when you report a clean
run.

## When the repo already has a linter

Run it as well, and never switch its rules off. A finding both linters
report is one violation to fix once. Known ones:

- `@shadcn/lint`: `no-restyle`, `no-raw-colors`, `no-arbitrary-values`,
  `no-inline-styles`, `no-unknown-classes`, `require-static-classes`. Runs
  under ESLint or Oxlint for React, Vue and Svelte.
- Atlassian: `@atlaskit/eslint-plugin-design-system` (`ensure-design-token-usage`,
  `no-deprecated-design-token-usage`, `no-unsafe-design-token-usage`) and
  `@atlaskit/stylelint-design-system`.
- `stylelint-declaration-strict-value` (rule `scale-unlimited/declaration-strict-value`)
  to require variables for chosen properties.
- `eslint-plugin-tailwindcss` rule `tailwindcss/no-arbitrary-value`.
- ESLint `no-restricted-imports`, with a message that names the approved import.

This linter covers what those leave open in a given repo: plain CSS, unknown
custom properties, deprecated components from a component map, declared
contrast pairs, and projects with no JavaScript lint setup at all.

## Evidence

- Lint feedback works on agents: in the published `@shadcn/lint` evaluation
  almost every task converged in one feedback round.
- The same project's red-team found two escapes its JSX rules do not see: a
  raw value moved into a plain CSS file, and a newly minted theme token.
  DS005, the plain-CSS scan and the "never add to the token file" rule exist
  for those.
- A practitioner report on enforcing a design system for agents recommends
  starting with colour, because enforcing spacing early led agents to invent
  token names, and banning new lint suppressions in changed files.

## Sources

- WCAG 2.2: https://www.w3.org/TR/WCAG22/ ; Understanding contrast (minimum): https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- `@shadcn/lint` rules and evaluations: https://github.com/shadcn-ui/lint/blob/main/docs/rules.md , https://github.com/shadcn-ui/lint/blob/main/docs/evals.md
- Atlassian ESLint and Stylelint plugins: https://atlassian.design/components/eslint-plugin-design-system/ensure-design-token-usage/usage , https://atlassian.design/components/stylelint-design-system/configuration-and-setup
- stylelint-declaration-strict-value: https://github.com/AndyOGo/stylelint-declaration-strict-value
- eslint-plugin-tailwindcss: https://github.com/francoismassart/eslint-plugin-tailwindcss
- ESLint `no-restricted-imports`: https://eslint.org/docs/latest/rules/no-restricted-imports
- Builder.io, making agents follow a design system: https://www.builder.io/blog/how-to-make-ai-agents-follow-your-design-system
- DTCG Format 2025.10: https://www.designtokens.org/tr/2025.10/format/
