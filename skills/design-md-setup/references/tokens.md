# Stage `tokens`: existing tokens to DTCG 2025.10

Turns the tokens a `DESIGN.md` declares, or the ones a project already has in
code, into valid DTCG 2025.10 files (the Design Tokens Community Group
format, often called the W3C token format) without changing what they mean.
A `DESIGN.md` holds the short list of values with their roles; the full set,
with aliases, themes and descriptions, belongs in a structured file that
tools read and agents open on demand. Written from habit, a token file comes out in the
pre-2025 draft shape: hex strings, `"16px"` strings, aliases flattened into
copies, an `em` value passed off as a dimension. The stable format accepts
none of those. A script does the conversions that are mechanical and
validates the result; what the format cannot express is reported, not forced.

It converts. A new semantic layer, new roles or a build pipeline that turns
tokens into platform code (Style Dictionary, Terrazzo) are other jobs.

## What converts automatically

| Source | Command |
| --- | --- |
| CSS custom properties, including a Tailwind v4 `@theme` block | `from-css` |
| One Tokens Studio or Style Dictionary JSON file, or an older DTCG draft | `upgrade` |
| The tokens a `DESIGN.md` declares, when the project has no token file of its own | `from-design` |
| A Tailwind JS config, a multi-file Tokens Studio theme set, values in a document | No automatic path. Convert each colour with `color`, write the file by hand from `tokens-dtcg-2025-10.md`, validate it, and say it was done by hand |

## Workflow

1. **Name the source and its owner.** One file owns each value. Convert from
   that file; never retype values from a screenshot or a document.
2. **Convert with the script.**

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/dtcg.py" from-css src/styles/tokens.css --out-dir tokens --name base
   python3 "${CLAUDE_SKILL_DIR}/scripts/dtcg.py" upgrade tokens/legacy.json -o tokens/brand.tokens.json
   python3 "${CLAUDE_SKILL_DIR}/scripts/dtcg.py" from-design DESIGN.md -o design-system/design.tokens.json
   python3 "${CLAUDE_SKILL_DIR}/scripts/dtcg.py" color "hsl(12 60% 45% / 0.4)"
   ```

   `from-css` writes `:root` and `@theme` to `<name>.tokens.json`, each other
   selector to its own file holding only its overrides, and a resolver
   document when there is more than one file. Use `--name` and `--out-dir` to
   get the file names the user asked for. If you rename a file afterwards,
   update every `$ref` in the resolver document to the new name.

   `from-design` writes the colours, radii, spacing and typography a
   `DESIGN.md` front matter declares, group names kept (`colors.light.surface`
   stays a `light` group; it does not become a theme file). Use it only when
   the project has no token source in code. Where one exists, that file owns
   the values: convert it instead and report any difference from `DESIGN.md`
   as drift. Never keep two token files that claim the same values, and
   regenerate the output from its one source instead of editing it.
3. **Check that every extra file is a theme.** A selector such as `.dark` or
   `[data-theme="dark"]` is one. A custom property scoped to a component
   (`.card { --card-pad: … }`) is not, and the script cannot tell: delete
   that file and its context from the resolver document, leave the property
   in the CSS, and report it.
4. **Read stderr.** `skipped` and `cannot convert` lines name everything the
   format cannot express, and `note` lines say what was dropped (a `var()`
   fallback). Handle each by the table in `tokens-dtcg-2025-10.md`, next to
   this file: usually leave it in the source and name it in the report.
   Never coerce `em` or `%` into `px`.
5. **Keep the meaning.** Aliases stay aliases. Names, groups and descriptions
   stay. No renaming for tidiness, no new semantic tokens, no filled-in
   defaults.
6. **Validate, and know when to stop.**

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/scripts/dtcg.py" validate tokens/base.tokens.json
   python3 "${CLAUDE_SKILL_DIR}/scripts/dtcg.py" validate tokens/dark.tokens.json --with tokens/base.tokens.json
   ```

   Each finding is `token.path: CODE message`; the code table in the
   reference says which are safe to fix. `--with` supplies the base file so
   aliases across files resolve. Fix the safe ones and run again. When only
   findings without a safe fix remain, stop: exit 0 is not the goal.
7. **Report what has no safe fix; do not patch it.** An alias whose target
   does not exist (T005) and a circular chain (T007) cannot be repaired
   without knowing the intent. Leave those tokens exactly as they are, name
   them, and ask the owner. Do not invent the target, guess a value or delete
   the token to get a clean run.
8. **Report** the files written, each skipped declaration by name and why,
   every warning, and what needs the owner.

## Output

- `.tokens.json` files that pass `validate`, or a report naming each finding
  that needs the owner.
- Every colour an object with `colorSpace` and `components`; every dimension
  and duration an object with `value` and `unit`.
- The same token names, aliases and descriptions as the source.
- Theme files that contain overrides only.

## Gotchas

- **`"#ff0000"` is the old draft.** In 2025.10 it is invalid as a colour
  value; `hex` survives only as an optional fallback inside the object.
- **Dimensions are `px` or `rem`. Durations are `ms` or `s`.** Nothing else.
- **Font weights are lower-case** (`semi-bold`) or a number. `"Bold"` fails.
- **A missing `$type` is often valid.** A token takes its type from itself,
  from the token it aliases or from a parent group. `upgrade` maps a legacy
  `type` and never guesses a missing one. When T001 is real, put `$type` on
  the group only if every value in it is plainly that type, and say so in
  the report; otherwise ask.
- **A warning still exits 0.** T009 means an alias or pointer went through
  `$extends` or `$ref` and was not checked. Name it in the report; do not
  call the file fully validated.
- **`upgrade` reads a unitless legacy dimension as `px`**, the Tokens Studio
  convention. In a Style Dictionary source a unitless size may have meant
  `rem`: check with the owner before trusting it.
- **A unitless Tokens Studio line height may mean pixels in Figma.** `upgrade`
  keeps it as a multiplier; check a value above about 4 with the owner.
- **`typography` needs all five fields.** A partial one is reported, not
  completed with defaults.
- **Do not delete the old file yet.** Tool support for 2025.10 is uneven;
  confirm the consumer reads the new one first.
- **An exporter's zero exit is not validity.** Validate files produced by
  other tools as well. The official DESIGN.md CLI also exports DTCG, Tailwind
  themes and CSS variables, and exits 0 whatever the state of the file;
  running it downloads a package, so ask first and pin the version.
- **`DESIGN.md` motion tokens and component tokens are not converted** by
  `from-design`. Say so when the file has them.
