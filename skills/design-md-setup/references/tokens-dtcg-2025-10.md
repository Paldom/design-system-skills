# DTCG Design Tokens Format 2025.10 digest

Version 2025.10, dated 28 October 2025, is the first stable release from the
Design Tokens Community Group: a Format module, a Color module and a
Resolver module. It is a Final Community Group Report, considered stable and
intended for implementation, and it is not a W3C Standard. This digest was
checked against the three modules on 2026-12-04; where they disagree with
this file, they win.

**Contents:** [Tokens and groups](#tokens-and-groups) · [Types](#types) ·
[Aliases](#aliases) · [Files and themes](#files-and-themes) ·
[From older shapes](#from-older-shapes) · [What the format cannot say](#what-the-format-cannot-say) ·
[Validator codes](#validator-codes) · [Tool support](#tool-support) · [Sources](#sources)

## Tokens and groups

- An object with `$value` is a token. An object without it is a group.
- A token's type comes from its own `$type`, else from the token it aliases,
  else from the nearest ancestor group that sets `$type`. With no type from
  any of these the token is invalid. A type is never inferred from the value.
- Names are case-sensitive. A leading `$` is not allowed, and neither is a
  `{`, a `}` or a `.` anywhere in a name.
- Other properties: `$description` (string), `$deprecated` (`true`, `false`
  or a string explaining what to use), `$extensions` (vendor data, keyed by
  reverse domain name, which tools have to keep), `$extends` (groups only).

## Types

| `$type` | `$value` |
| --- | --- |
| `color` | `{ "colorSpace": "srgb", "components": [0.722, 0.259, 0.18], "alpha": 0.4, "hex": "#b8422e" }`. `colorSpace` and `components` are required; `alpha` (0 to 1) defaults to 1; `hex` is an optional six-digit fallback. Colour spaces: `srgb`, `srgb-linear`, `hsl`, `hwb`, `lab`, `lch`, `oklab`, `oklch`, `display-p3`, `a98-rgb`, `prophoto-rgb`, `rec2020`, `xyz-d65`, `xyz-d50`. A component may be the string `"none"` |
| `dimension` | `{ "value": 16, "unit": "px" }`. Units: `px` or `rem` only. The unit is required even for 0 |
| `duration` | `{ "value": 240, "unit": "ms" }`. Units: `ms` or `s` |
| `fontFamily` | `"Inter"` or `["Inter", "system-ui", "sans-serif"]` |
| `fontWeight` | Numeric, 1 to 1000, or a keyword: `thin`, `hairline`, `extra-light`, `ultra-light`, `light`, `normal`, `regular`, `book`, `medium`, `semi-bold`, `demi-bold`, `bold`, `extra-bold`, `ultra-bold`, `black`, `heavy`, `extra-black`, `ultra-black`. Other spellings, including capitalised ones, are invalid |
| `cubicBezier` | `[0.2, 0, 0, 1]`: four numbers, the first and third within 0 to 1 |
| `number` | A JSON number |
| `typography` | Object with all of `fontFamily`, `fontSize` (dimension), `fontWeight`, `letterSpacing` (dimension), `lineHeight` (number, a multiple of the font size) |
| `shadow` | Object, or array of objects, with `color`, `offsetX`, `offsetY`, `blur`, `spread`; optional `inset` |
| `border` | `color`, `width` (dimension), `style` (stroke style) |
| `transition` | `duration`, `delay`, `timingFunction` (cubic bezier) |
| `gradient` | Array of `{ "color": ..., "position": 0.5 }` |
| `strokeStyle` | `solid`, `dashed`, `dotted`, `double`, `groove`, `ridge`, `outset`, `inset`, or `{ "dashArray": [...], "lineCap": "round" }` |

A string such as `"#ff0000"` or `"16px"` under `$value` is the pre-2025
draft shape and is not valid for `color` or `dimension`.

## Aliases

- `"{color.accent.base}"`: the whole value is the reference, and it may only
  point at a token, never at a group. It resolves to the target's `$value`.
- Chains are allowed. A reference that resolves to nothing, or a chain that
  loops, is an error that tools must report. Neither has a safe automatic fix.
- Sub-values of composite tokens may be aliases too.
- JSON Pointer references (`{ "$ref": "#/color/accent/base/$value" }`) also exist for
  reaching inside a value. The bundled validator reports them as unchecked.

## Files and themes

- Extensions: `.tokens` or `.tokens.json`. Media type `application/design-tokens+json`.
- A theme file holds only the tokens it overrides. A resolver document ties
  the files together:

```json
{
  "version": "2025.10",
  "sets": { "base": { "sources": [{ "$ref": "base.tokens.json" }] } },
  "modifiers": {
    "theme": {
      "contexts": { "light": [], "dark": [{ "$ref": "dark.tokens.json" }] },
      "default": "light"
    }
  },
  "resolutionOrder": [{ "$ref": "#/sets/base" }, { "$ref": "#/modifiers/theme" }]
}
```

`version` and `resolutionOrder` are required. A modifier needs at least one
context; a context's source list may be empty. The file extension is
`.resolver.json`.

## From older shapes

| Source | Becomes |
| --- | --- |
| `value`, `type`, `description` (Style Dictionary, Tokens Studio) | `$value`, `$type`, `$description` |
| Tokens Studio `spacing`, `sizing`, `borderRadius`, `borderWidth`, `fontSizes`, `letterSpacing`, `paragraphSpacing` | `dimension` |
| `fontFamilies`, `fontWeights` | `fontFamily`, `fontWeight` |
| `lineHeights`, `opacity` | `number` |
| `boxShadow` | `shadow` |
| `"#b8422e"`, `"rgb(…)"`, `"hsl(…)"` | colour object |
| `"8px"`, `"1rem"`; a unitless `"16"` on a dimension | dimension object (unitless means px) |
| `"120%"` line height | `1.2` |
| `"Bold"`, `"SemiBold"`, `"Regular"` | `bold`, `semi-bold`, `regular` |
| `{color.accent.base}` | unchanged; the older `$color.accent.base` form becomes `{color.accent.base}` |
| CSS `var(--color-accent-base)` | `{color.accent.base}` |

## What the format cannot say

| Value | Do this |
| --- | --- |
| `em`, `%`, `vw`, `ch` lengths | Not a `dimension`. Leave it in the source stylesheet and report it. Convert only when the meaning is truly unitless (a percentage line height) |
| `calc()`, `clamp()`, `min()`, `max()` | Leave in the stylesheet and report |
| Named colours, `color-mix()`, `currentColor` | Resolve by hand to a concrete colour, or leave and report |
| A shadow or font shorthand string | Split into the composite fields by hand |
| A missing field of a composite | Report it. Do not fill it with a default |

## Validator codes

`dtcg.py validate` prints `token.path: CODE message`. All are errors except
T009, and a run with warnings only still exits 0: a T009 means that part of
the file was not checked, so name it in the report.

| Code | Meaning | Safe to fix without the owner? |
| --- | --- | --- |
| T001 | No `$type` on the token, the token it aliases or a parent group | Yes, on the group, when every value in it is plainly that type; say so in the report. Otherwise ask |
| T002 | Unknown `$type` (often a Tokens Studio name) | Yes: `upgrade` maps the known ones |
| T003 | Value has the wrong shape, usually a legacy string | Yes: `upgrade` |
| T004 | Unit not allowed for the type | No: the format has no such unit; report it |
| T005 | Alias target, or the group an `$extends` names, does not exist | No. Leave the token as it is and ask. Across files, pass `--with` |
| T006 | Alias points at a group | No |
| T007 | Circular alias chain | No. Leave every member as it is and ask |
| T008 | Name contains `{`, `}` or `.` | Renaming changes every reference: ask |
| T009 | Warning: unknown `$` property, a `$ref` (JSON Pointer) that was not resolved, or an alias into a group that uses `$extends` or `$ref` | Review by hand and report it as unchecked |
| T010 | Colour field invalid | Yes, by re-running `color` on the source value |
| T011 | Invalid font weight | Yes: lower-case name or number |
| T012 | Composite field missing, unknown or mistyped | Missing: no, report it. Mistyped: yes |
| T013 | A token with child members, or a group member that is not an object | Usually a flat legacy file: `upgrade` |

Do not run `validate` on the `.resolver.json` file; it is not a token file and
exits 2.

## Tool support

Support is uneven, so check the consumer before deleting the old file:
Style Dictionary says the latest format does not have full support yet and is
work in progress in version 5; Figma exports variable modes to JSON and
imports JSON in the DTCG format, without saying which revision; Google's
DESIGN.md CLI has a `dtcg` export that exits 0 whatever the lint state, so
validate its output.

## Sources

- Format module: https://www.designtokens.org/tr/2025.10/format/
- Color module: https://www.designtokens.org/tr/2025.10/color/
- Resolver module: https://www.designtokens.org/tr/2025.10/resolver/
- Release announcement: https://www.w3.org/community/design-tokens/2025/10/28/design-tokens-specification-reaches-first-stable-version/
- Style Dictionary and DTCG: https://styledictionary.com/info/dtcg/
- Figma variable modes and export: https://help.figma.com/hc/en-us/articles/15343816063383-Modes-for-variables
- Tokens Studio token format: https://docs.tokens.studio/manage-settings/token-format
- DESIGN.md CLI export: https://github.com/google-labs-code/design.md
