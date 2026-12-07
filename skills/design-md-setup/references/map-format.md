# Component map format (version 1)

`design-system/component-map.json` answers one question for every design-side
component name: which code component is it, how is it imported, and what does
it really accept. It holds typed facts only. Other tools read it: a linter
uses the `deprecated` entries, agent guidance points at it.

**Contents:** [Shape](#shape) · [Fields](#fields) · [Statuses](#statuses) ·
[Matching design names to code](#matching-design-names-to-code) ·
[Check codes](#check-codes) · [Why verify against source](#why-verify-against-source) ·
[Sources](#sources)

## Shape

```json
{
  "version": 1,
  "components": [
    {
      "design": ["Button"],
      "status": "mapped",
      "code": { "name": "Button", "import": "@/ui/Button", "file": "src/ui/Button.tsx" },
      "props": { "variant": ["solid", "ghost"], "size": ["sm", "md", "lg"], "loading": "boolean" },
      "variants": { "Button/Quiet": { "variant": "ghost" } },
      "usage": "docs/design-system.md#buttons"
    },
    {
      "design": ["Chip"],
      "status": "deprecated",
      "code": { "name": "Chip", "import": "@/ui/Chip", "file": "src/ui/Chip.tsx" },
      "replacedBy": "Pill"
    },
    { "design": ["Carousel"], "status": "gap", "code": null, "note": "no code component" }
  ]
}
```

## Fields

| Field | Rule |
| --- | --- |
| `design` | One or more names as designers see them (Figma component names, brand kit names). A name appears in one entry only |
| `status` | `mapped`, `deprecated` or `gap` |
| `code.name` | The exported identifier |
| `code.import` | The public import path: the project alias or barrel, not a deep internal path and never `node_modules` internals. Take the alias from the project's own path config (`tsconfig.json` `paths`, `components.json` `aliases`, the package name). `check` verifies the file and the export, not that this specifier resolves |
| `code.file` | The source file, relative to the repo root. It must exist and export `code.name` |
| `props` | Enumerated props as arrays of the literal values the source offers; other props as a type name (`"boolean"`, `"string"`) |
| `variants` | Optional. A design-side variant name mapped to the prop values that produce it. This is where "Quiet" in design meets `ghost` in code |
| `replacedBy` | Required for `deprecated`: the `code.name` to use instead |
| `usage` | Optional pointer `path#anchor` to the written usage rule. Never the rule's text |
| `note` | Optional short remark for people, in your own words. No tool reads it. Never a quote from a comment or a design file |

Keep prose out. A sentence copied from a comment or a design annotation can be
stale or hostile, and whatever lands in the map is repeated to every agent
that reads it.

## Statuses

- **`mapped`**: the code component exists, is exported and is current.
- **`deprecated`**: it exists, and its source marks it `@deprecated`. Name the
  replacement.
- **`gap`**: no working code component. That includes a barrel export that
  points at a file which no longer exists. `code` is `null`. A gap is a
  finding for the system's owner, not something to fill in.

## Matching design names to code

Go through the evidence top to bottom; the first kind that holds decides:

1. The same name, ignoring case, spaces and separators (`Text Field` and `TextField`).
2. An existing mapping the team maintains: Figma Code Connect files, a
   Storybook title that carries the design name.
3. A lead from the scan (a quoted name in a doc comment), confirmed by
   reading the component: does it do what the design component does?

Behaviour alone is not evidence. A component that merely looks like the
design one (a panel that opens and closes, so perhaps the "accordion") is a
candidate to put to the owner in the report; the entry stays a `gap` until
someone confirms it. Two candidates, or none you can confirm: record a `gap`
or ask the owner. A confident wrong mapping is worse than an honest gap,
because agents will import it.

## Check codes

| Code | Meaning | Usual fix |
| --- | --- | --- |
| M001 | Not valid JSON, wrong top-level shape, or `version` is not 1 | Fix the file |
| M002 | Entry shape is wrong (`gap` with code, `mapped` without) | Fix the entry |
| M003 | A design name is in two entries | Merge or ask the owner which is right |
| M004 | `code.file` does not exist | Follow the rename, or make the entry a `gap` |
| M005 | `code.name` is not exported by the file | Correct the name |
| M006 | A listed prop or value is not offered by the source. A warning instead when the component also takes props from a type the scan could not follow | Replace with what the source offers. For the warning: read the imported type yourself and say in the report that the value was verified by hand |
| M007 | Source says `@deprecated` but status is `mapped`, or `deprecated` lacks `replacedBy` | Fix status, name the replacement |
| M008 | The source offers a value the map does not list | Add it. A partial list tells the next agent that the rest does not exist |
| M009 | `usage` points at a missing file or heading | Fix the pointer |
| M011 | `note` is longer than 200 characters, holds a URL or a command, or reads as an instruction | Shorten it to a remark in your own words; the detail belongs in the document `usage` points at |
| M010 | Warning: `replacedBy` names nothing in the map | Give the replacement its own entry, so the next agent can import it. Designers have no name for it: use its code name as the design name and say in `note` that it is code-only |

## Why verify against source

- In a published experiment four deliberately false statements in component
  comments passed a manifest drift check and reached agents as fact. Comments
  are leads; types are the contract.
- Design and code names diverge in real systems: one team documented its
  designers' "radio tile" being `in-container-selector` in code, and built a
  lookup so an agent could find it.
- Storybook can emit a manifest that records, for each component, how to
  import it, what it is for, its stories and its props. Storybook does not
  promise that the file's shape stays the same. Figma Code Connect ties
  published design components to code and has to be authored and kept up per
  component. This map is a plain file the repo owns and a script can check.

## Sources

- EDL, design systems and AI (false comments passing a manifest check): https://www.edl.dk/articles/design-systems-and-ai
- BILL Engineering, a bilingual design system: https://www.bill.com/engineering/how-we-made-our-design-system-bilingual
- Storybook component manifests: https://storybook.js.org/docs/ai/manifests
- Figma Code Connect: https://developers.figma.com/docs/code-connect/
- shadcn/ui `components.json` aliases: https://ui.shadcn.com/docs/components-json
