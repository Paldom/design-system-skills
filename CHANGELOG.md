# Changelog

All notable changes to this repository's skills are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org) on the plugin manifest
(breaking skill-interface change → major, new skill → minor, fix → patch).

## [Unreleased]

## [0.2.0] - 2026-12-28

`ui-deslop` learns to look at the page: it takes the clutter out and leaves the decoration alone.

### Changed
- `ui-deslop` now also works by eye: a list of what to look for on the rendered page, most important
  first, from 122 before/after pairs the maintainer rated (`references/by-eye.md`). It leaves alone
  decoration it used to report or remove: coloured glow, gradient text, an italic headline word, icon
  tiles in one shared tint, a headline label that tells real news. The ratings are the maintainer's
  choice, not a measurement; against 0.1.0 no test case got worse and none got measurably better.
- `ui-deslop` takes in what three public lists of December 2026 add, by Grant Evans, Gokhan Egri and
  `unslop-anything`: plain headings instead of slogans, no line of explanation under every field, a
  coloured badge only for the exception, rows that can be clicked across their whole width, nothing that
  jumps, no dialog on top of a dialog, and no failed load that looks like an empty list. Where those lists
  ban decoration the maintainer rated as no fault, the rating wins.
- `ui-deslop` holds back more: a number in the list is no reason to touch what looks right, real facts,
  handlers and ways to sign in stay, a finding that misreads the code is reported instead of forced, and
  a page that breaks at phone width or a link that leads nowhere is named.
- `ui-deslop` scanner: S05 finds a box with one thicker side in every common form (theme and grey
  colours, inline styles, inset shadows, thin strips, `::before`, nested CSS, shadcn cards). S03 fails only
  when icon tiles differ in colour. S01 counts a CSS label as often as the pages use it and skips buttons.
  Figures in a component's data are seen, field hints and table cells are not reported. S02 is a
  judgement call, and S04, S11 and S12 are gone. A folder without UI files is an error, no clean result.
- `ui-deslop` description: it names what the skill looks for now, and it leaves new pages, design rules and
  native apps alone. On Claude Opus 5.6 the old wording also loaded on four such requests, 9 of 9 times
  each; the new one never does. On a fresh sealed set it loads on 8 of 8 prompts it should and 0 of 8 it
  should not.
- `ui-deslop` outcome: on Claude Opus 5.6 the tests show no gain over no skill (33 of 35 runs with it, 32
  without). Version 0.1.0 had passed 24 of 25 against 15 on Opus 5.5. The README says what that means.
- `ui-deslop` waivers: naming the owner is no longer enough, the reason has to say what they supplied or
  confirmed.
- `ui-deslop` tests: four cases no longer fail a page for keeping a coloured glow, because that is no
  fault any more; the case whose `DESIGN.md` bans it still does. Two new cases cover one-sided borders
  and plain words.
- README shortened by about a quarter: the stage table is folded into the five steps, the
  measurement notes are four short bullets, and the overview picture leads the page again.
- The demo's two tool lines are now checked against the real run as well
  (`assets/demo/real-tools.txt`), and `make visuals` also renders `assets/social-preview.png`
  from the picture's spec.
- README corrections: which files Claude Code loads, that `follow-design-md` measured no effect in both
  of its first Opus 5.5 runs, what `lint` refuses and that a gate is added on request, the source line
  about public files, when `CLAUDE.md` gets the pointer, and which colours the linter does not see.
- CI now runs the visuals check, so the README's published pass counts are held to the evidence records
  on every PR. The social card carries the project's name.

## [0.1.0] - 2026-12-07

First release: three skills, each measured against a real agent with and without the skill.

### Added
- `ui-deslop`: scans UI code for the measured tells of generic AI-generated design and repairs them; never invents proof.
- `follow-design-md`: builds UI by the project's `DESIGN.md` and design system. It reads the tokens and the
  role the prose gives each one before coding, uses the repo's real components and token variables, reports
  gaps instead of inventing, and tells a visual `DESIGN.md` from other documents with that name.
- `design-md-setup`: sets a project up to work from a `DESIGN.md` in six checked stages.
  `spec` turns brand material into a `DESIGN.md` backed by an evidence ledger, or checks an existing or
  downloaded file by itself (prose that contradicts the tokens, references that point at nothing, colours
  with no stated role, component contrast); `tokens` converts tokens (the ones the spec declares, CSS
  variables or older JSON) to DTCG 2025.10 and validates them; `map` matches design component names to
  code, verified against source; `guidance` writes the load path: the `AGENTS.md` and `CLAUDE.md` pointer
  block, an optional `@DESIGN.md` import for Claude Code, and a project skill that holds pointers, the
  build steps and eight rules for any brand; `lint` checks UI source against the tokens and the map and
  wires the check as a gate; `review` measures a rendered page against the tokens (`snapshot.js` in the
  browser, `ds_lint.py render` on what it returns: colours, fonts, sizes, radii, real contrast, overflow
  at 320 px, target size) and keeps findings judged on screenshots apart, one rule each. `spec` also
  records what the product is, who uses it and which real material exists, as ledger rules that open
  the Overview or stay open questions.
- `docs/setup-prompt.md`: a paste-ready goal that runs the stages in order against a repository.
- Evidence for every skill in its `evals/evidence.jsonl`: loading judged on sealed prompts, outcome as
  case runs passed with and without the skill. The README carries the numbers and what they do not show.
- The gate: `make check` (validator, ruff, trigger scoring, self-tests, visuals check), `make live` to
  measure against a real agent, `make release-check` before publishing.
- README as a landing page: the whole flow in one line, a "What you get" list, the first command with
  its real output and a mocked terminal demo after it, skill and stage tables, a how-it-works diagram in
  Mermaid with its numbered steps, the measured results as tables, and a fit table.
- The demo is a storyboard (`assets/demo/demo.json`) compiled into a session and rendered as a GIF:
  nothing is executed, and the prompt, the checker's output and the reply are cut from one real run,
  kept beside it. `make visuals` regenerates it and lints the README's diagram; `make visuals-check`
  fails when the demo shows something the real run did not have, or when the results table or the
  count in the README's pitch differs from the evidence records. `docs/visuals.md` has the detail.
