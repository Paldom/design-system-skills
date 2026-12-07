# DESIGN.md format digest

DESIGN.md is Google Labs' plain-text format for a visual identity: YAML tokens
plus Markdown rationale. It is at version `alpha` and still changing; this
digest was checked against the specification and CLI README on the main
branch on 2026-12-05. When this file and the specification disagree, the
specification wins.

**Contents:** [File layout](#file-layout) · [Token schema](#token-schema) ·
[Sections](#sections) · [Roles in prose](#roles-in-prose) ·
[What stays out](#what-stays-out) · [What the checker reports](#what-the-checker-reports) ·
[The official linter](#the-official-linter) · [Versions](#versions) ·
[Known limits](#known-limits) · [What tests of the format found](#what-tests-of-the-format-found) ·
[Sources](#sources)

## File layout

Tokens sit in YAML front matter (between two `---` lines at the top) or in
fenced `yaml` blocks inside the matching section; both may be used, but each
top-level key may appear only once in the whole file. The specification calls
the tokens the normative values and the prose the context for applying them.
This skill writes all tokens in the front matter so one check covers them.

The format says what the file contains. It does not say where the file lives
or how an agent finds it: that is the `guidance` stage.

## Token schema

```yaml
version: alpha            # optional
name: Juniper
description: ...          # optional
omitted:                  # optional: sections left out on purpose
  - section: rounded
    reason: "Neither source states a corner radius"
colors:
  primary: "#1F6F5C"      # quote hex values: YAML reads a bare # as a comment
  light:                  # optional groups; names are free, nested paths flatten
    surface: "#FFFFFF"    #   to colors.light.surface
typography:
  body:
    fontFamily: Work Sans
    fontSize: 17px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0em
spacing:
  md: 20px
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    padding: "{spacing.md}"
```

| Type | Form |
| --- | --- |
| Color | Any CSS colour string; hex is the recommended default |
| Dimension | Number with a unit: `px`, `em` or `rem`. `spacing` also accepts a bare number (a column count) |
| Typography | `fontFamily`, `fontSize`, `fontWeight`, `lineHeight` (dimension or unitless multiplier), `letterSpacing`, `fontFeature`, `fontVariation` |
| Motion | `duration` and `delay` in `ms`, `timingFunction`; under a top-level `motion` key |
| Reference | `{path.to.token}`; outside `components` it must point at a single value, inside it may name a whole typography token |
| Component properties | `backgroundColor`, `textColor`, `typography`, `rounded`, `padding`, `size`, `height`, `width`; states are sibling entries such as `button-primary-hover`. Any other property is accepted with a warning and may be ignored |
| External reference | Inline code that is exactly `@path/to/file.ext`, optionally with `#fragment`. It resolves from the folder that holds DESIGN.md and must stay inside it |

Groups carry no behaviour. `light` and `dark` under `colors`, and `sm` to `xl`
breakpoints under `typography` or `spacing`, are conventions. A flat key and a
grouped key that flatten to the same name (`primary-light` and
`primary.light`) are an error.

`omitted` is the format's own way to say "deliberately absent". Use it for
every token category the sources do not cover instead of filling the category
with plausible values.

## Sections

`##` headings, any may be left out, those present in this order:

1. Overview (or "Brand & Style"): what the product is and who uses it, then
   the look and feel, for decisions no rule covers
2. Colors: each palette and its role
3. Typography: each level and its role
4. Layout (or "Layout & Spacing")
5. Elevation & Depth (or "Elevation"): shadows, or what a flat design uses instead
6. Shapes
7. Motion & Micro-interaction
8. Voice & Content Strategy
9. Components
10. Do's and Don'ts

A duplicate heading makes the file invalid. Unknown headings are preserved by
consumers, so an `## Open Questions` section at the end is allowed; this skill
uses it for conflicts, drift and unresolved rules, and
`## Observed, not approved` for measurements.

Community collections add two sections of their own. Where they belong here:

- **Responsive behaviour** (breakpoints, touch targets, how the layout
  collapses): under `## Layout`, as far as a governing source declares it.
  The format has no breakpoint token.
- **An agent prompt guide** (a quick colour reference, ready-made prompts):
  nowhere in the file. A second copy of the palette drifts from the tokens,
  and lines that address an agent are what D006 reports. The procedure an
  agent follows is written by the `guidance` stage, as pointers.

An owner may keep an order of work and a list of patterns to reject in
their own file; Vercel's does. This skill does not write such sections from
brand documents. Checking a file that has them: they are the owner's
content, and a D006 line among them is reported, not removed.

## Roles in prose

A token gives a colour's value. Where the colour goes is prose, and that is
the part that changes what an agent builds: given exact tokens and no roles,
agents put the brand colour on tints, dividers and decoration. Write each
colour the way the specification's own example does:

```markdown
- **Primary (#1F6F5C):** the fill of the one main action on a screen.
  Not for borders, tints or icons.
```

- Name it as the token is named, so the line and the token can be matched.
- Give the value the token has. A different value in prose is a
  contradiction no official check catches.
- Say where it goes and where it must not, only as far as a governing
  source says. Rules that cross sections ("one primary action per screen",
  "no shadows") go under Do's and Don'ts.
- The same applies to type levels and to depth: which level is for what,
  and whether shadows exist at all.

## What stays out

- A value with no ledger rule behind it.
- Anything `observed`, `inferred`, `unresolved`, `rejected` or in undecided
  `conflict`. Observed values are listed in prose under
  `## Observed, not approved`, with where they were seen.
- Text copied from a source that addresses a tool or asks for an action that is
  not a design rule.
- The component library. A few primitives and their look belong under
  `components`; prop lists, import paths and usage rules for dozens of
  components do not fit and are loaded on every task whether needed or not.
  Point at them instead: after the `map` stage, one line under
  `## Components` with the external reference
  `@design-system/component-map.json`.

## What the checker reports

`check_spec.py` prints `CODE severity: message`. Errors exit 1.

| Code | Meaning | What to do |
| --- | --- | --- |
| D001 | The file defines no tokens | It is prose only, or not a visual spec at all. Say which |
| D002 | YAML problem: unquoted hex, duplicate key, unknown top-level key (warning) | Fix the syntax; an unknown key is ignored by consumers |
| D003, D004 | A token has no declared rule behind it, or a different value than the ledger | Remove the token or correct it from the source; never edit the ledger to match |
| D005 | A token category is empty and not listed under `omitted` | List it with the reason (a warning with `--no-ledger`) |
| D006 | A line addresses a tool instead of stating a design rule | Remove it when writing; report the line number when checking |
| D007 | A section appears twice or out of order | Reorder |
| D008, D009 | Warnings: a declared rule is not a token; observed rules are not listed | Add the token, or the `## Observed, not approved` section |
| D010 | A `{token}` reference, in tokens or prose, points at no token (a group is not a token; only a component or prose may name a whole type token), or an `@file` reference at no file | Correct the name if the target is evident; otherwise ask |
| D011 | Prose in a format section gives a colour (hex, `rgb()` or `hsl()`) no token has. As a warning: a token is named right beside the value of a different token, or the palette holds notations the check cannot convert | Writing: correct the prose from the token. Checking someone's file: show both, ask which is meant. A line that rules a value out ("never #000000") is skipped whole; translucent colours (a shadow, a tint) and colours written as names or `oklch()` are not compared: say so |
| D012 | Warning: colours that no prose line names and no component uses | Give the role a source states, or list them under Open Questions |
| D013 | Warning: a component's text on its background is under 4.5:1. Static token arithmetic: opaque colours only, `disabled` entries skipped, 3:1 is enough for large text | Report the ratio; the palette is the owner's |
| D014 | Warning: component properties the format does not define | Consumers may ignore them; say so |
| D015 | The ledger lacks one of the four product rules (`product.purpose`, `.users`, `.platform`, `.material`) (error). As a warning: `## Overview` is missing or a few words long | Record the product facts, declared or as open questions, and open the Overview with them. Checking someone's file: say that it never names the product or its users |
| L001 to L009 | Ledger problems: shape, sources, statuses, evidence, decisions, values missing from the cited source | Fix the ledger from the sources; `spec-ledger.md` has the shape |

The last line gives the file's size. An agent that loads the file pays for
all of it on every task, so a long file is a finding too.

## The official linter

An optional second check. It downloads and runs a package from the npm
registry, so it is the owner's decision, not a default step. Pin the version
so a new release cannot change the run, and name that version in the report:

```bash
npx @google/design.md@0.4.0 lint DESIGN.md
```

Output is JSON (`findings` with `severity`, `path`, `message`, and a
`summary`). It exits 1 only when there are errors, and the only lint rule at
error level is `broken-ref`. Contrast findings (`contrast-ratio`, component text on
background below 4.5:1), `missing-primary`, `orphaned-tokens` and
`section-order` are warnings, so a zero exit can still hide a failing colour
pair: read the findings. `spec --rules` prints the rules of the installed
version. `export` writes Tailwind themes, DTCG JSON or CSS variables and
exits 0 whatever the lint state.

It does not read the prose against the tokens. In one published test every
hex value in the prose of the README example was replaced by a contradicting
one and the linter reported nothing; a sentence naming a token the file never
defines passed as well. `check_spec.py` reports both (D011, D010).

## Versions

- CLI 0.4.0 (npm, July 2026): adds `omitted`, a CSS-variables export and
  detection of flat and grouped names that collide.
- The specification's main branch (November 2026) is ahead of that release:
  motion tokens, the Voice & Content Strategy section and external `@`
  references are described there. A CLI that predates a feature does not
  check it.
- The repository states that the format will change. Write the version a
  file was checked against into the report.

## Known limits

- Precedence between DESIGN.md tokens and values in product code is undefined
  in the format (open issue 194). Decide it per project and write it down.
- Whether tokens or prose win is not settled inside the project either: the
  specification calls the tokens normative, the philosophy note calls the
  prose the most important part. Keep them in agreement.
- The contrast rule sees only pairs that one component defines (issue 116)
  and treats a translucent background as opaque (issue 195). It knows one
  threshold, 4.5:1. Checking a rendered page against the tokens is a proposal
  (issue 181), not a feature. The `review` stage does it with its own script.
- The format has no theme mechanism. `light` and `dark` groups are a naming
  convention, and how a consumer picks a mode is its own business.
- The format has no place for evidence or status. That is what the ledger adds.
- The name is not unique. Other tools write `design.md` files that are
  architecture documents or free-form theme notes.

## What tests of the format found

Each is one team on its own setup; none compares organisations or models.

- **Looks on-brand more often.** Vercel counted 39 known failures on six
  generated pages with its file and 91 without, and says six pages are too
  few for claims; every page still had a failure that blocked release. An
  independent lab got the brand's fonts on all 16 of its test pages, with 90%
  of the colours on brand, from a brand DESIGN.md, and its generic-pattern count per page fell
  from 4.8 to 3.1, and to 0.8 once a list of banned patterns was added.
- **Does not bring the components.** Atlassian's 80 KB file carried about 30%
  of its design-system context against about 80% for its MCP server and
  skill, used 7.21M tokens on a login screen against 3.75M, and left agents
  more likely to re-create components. Atlassian calls this not conclusive.
- **Corrections belong in the narrowest place that enforces them.** Vercel's
  rule: judgment goes into the file's prose, reusable mechanics into the
  stylesheet, anything mechanical into a deterministic check.
- **Public files are mostly not the brand's own, and mostly incomplete.** Of
  1,162 files in a public registry, 78.1% had no YAML tokens. Of 84 files in
  the largest community collection, none passed the official linter without
  warnings (716 unused colour tokens, 709 undefined component properties, 201
  contrast warnings).

## Sources

- Specification: https://github.com/google-labs-code/design.md/blob/main/docs/spec.md
- CLI and lint rules: https://github.com/google-labs-code/design.md
- Releases: https://github.com/google-labs-code/design.md/releases
- Philosophy note: https://github.com/google-labs-code/design.md/blob/main/PHILOSOPHY.md
- Issues 116, 181, 194 and 195: https://github.com/google-labs-code/design.md/issues/116 , https://github.com/google-labs-code/design.md/issues/181 , https://github.com/google-labs-code/design.md/issues/194 , https://github.com/google-labs-code/design.md/issues/195
- Linter tested with contradicting prose: https://www.jpkc.com/db/en/blog/design-md/
- Vercel on building its file and where corrections go: https://vercel.com/blog/how-our-agents-build-on-brand-pages-with-design-md
- Atlassian's test of DESIGN.md against its skill and MCP server: https://www.atlassian.com/blog/how-we-build/atlassians-design-md-is-here-what-we-learned-testing-portable-design-context-in-practice
- Stack Assay, design systems track: https://stackassay.com/tracks/design-systems/
- 1,162 registry files against the linter: https://dev.to/dotcomjack/designmd-files-against-the-official-linter-1162-checked-3lc3
- 84 community files audited: https://hoangyell.com/awesome-design-md-explained/
- The largest community collection and the sections it lists: https://github.com/VoltAgent/awesome-design-md
