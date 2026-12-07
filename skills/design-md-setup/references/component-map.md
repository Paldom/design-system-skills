# Stage `map`: design component names to code, verified

Produces `design-system/component-map.json`: for every component name the
designers use, the code component behind it, how to import it and which prop
values it really accepts. Asked to write this by hand, an agent trusts the
usage comment over the type, maps a design component to a file a dead barrel
export still names, and fills a missing component with a plausible import.
Every agent that later reads the map then repeats the mistake. Here a script
reads the source and a second pass checks the finished map against it.

This is the part a `DESIGN.md` cannot carry. The file can say what a button
looks like; which component to import, from where and with which props is a
lookup, and an agent with only the prose rebuilds the button instead.

It is not Figma Code Connect and it writes no stories. The map can inform
both.

## Workflow

1. **Get the design-side names.** A Figma library export, a design doc, the
   component keys of the `DESIGN.md` (`button-primary`), a list from the
   user. If there is none, say so and use the code names as design names; do
   not make up a design vocabulary.
2. **Scan the code.**

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/component_map.py" scan <component dirs>
   ```

   Per component it prints the export, the import path, enumerated props with
   their literal values (from prop types and `cva` variant tables), whether
   the source marks it deprecated, and `leads`: names quoted in doc comments.
   It also lists `broken_exports`, re-exports whose file is gone.
3. **Match each design name to code**, in the order given in `map-format.md`,
   next to this file: the same name, a mapping the team already keeps, a lead
   you confirmed by reading the component. Nothing else counts. A component
   that only behaves like the design one is a candidate for the owner, and
   the entry stays a `gap` with `code: null`. So does a broken export.
4. **Write the map** in the format from `map-format.md`. Prop values come
   from the scan, never from a comment. List every value the source offers,
   not the ones the design happens to use. Take the import alias from the
   project's path config. Where design and code name a variant differently,
   record it under `variants`. Usage guidance is a `usage` pointer to the
   document, not its text. A component that replaces a deprecated one gets
   an entry of its own even when designers have no name for it: use the code
   name and note that it is code-only.
5. **Check.**

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/component_map.py" check design-system/component-map.json
   ```

   Findings read `<design name>: CODE message`; the code table is in the
   reference. Fix every error from the source. Read the warnings as well:
   exit 0 with a `cannot be verified` warning means that prop was not
   checked, and the report has to say who verified it.
6. **Point the `DESIGN.md` at the map**, when the project has a visual
   `DESIGN.md`. Under `## Components` (add the heading in the format's
   order if it is missing) put one line that names the map as an external
   reference, inline code that is exactly `@design-system/component-map.json`,
   and says it holds the code component, import path and props for each
   design name. Copy nothing from the map into the file. Then run the `spec`
   stage's checker, with `--no-ledger` if the project has no ledger: it
   confirms the reference resolves. Do not create a `DESIGN.md` here.
7. **Refreshing an old map?** Run `check` first and fix each finding from the
   source. Do not rewrite a map from scratch that mostly holds.
8. **Report** the counts (mapped, deprecated, gap), every gap and broken
   export, leads and candidates you could not confirm, and anything verified
   by hand.

## Output

- `design-system/component-map.json`, version 1, one entry per design name.
- `check` exits 0, and any remaining warning is explained.
- Every `mapped` and `deprecated` entry points at a file that exists and
  exports the named component; every listed prop value is in the source, and
  every enumerated value in the source is listed.
- Gaps are stated, never papered over.

## Gotchas

- **Comments are leads.** A usage comment naming a variant does not make it
  one. The union type does.
- **A barrel can export a ghost.** A re-export proves nothing when the file it
  names is gone. The scan reports it; map it as a gap.
- **The scan is regex, not a compiler.** It reads TypeScript and JavaScript
  components whose types are declared in the same file. Props spread in from
  an imported type, and the props of Vue or Svelte single-file components,
  come back as `not_followed`: read the file and its imports yourself, list
  what you verified, and never delete a true value to silence a warning.
- **Design and code disagree on names.** "Quiet" in the library may be `ghost` in code. Map the pair under `variants`; do not rename either side.
- **One design name, two components** (an old and a new one): the deprecated
  one gets status `deprecated` with `replacedBy`; ask if neither is marked.
- **Keep prose out of the map.** It is read by every later agent session. A
  sentence from a comment or a design annotation does not go into `note`.
