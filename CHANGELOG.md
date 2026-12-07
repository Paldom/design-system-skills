# Changelog

All notable changes to this repository's skills are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning: [SemVer](https://semver.org) on the plugin manifest
(breaking skill-interface change → major, new skill → minor, fix → patch).

## [Unreleased]

### Changed
- README shortened by about a quarter: the stage table is folded into the five steps, the
  measurement notes are six short bullets, and the overview picture leads the page again.
- The demo's two tool lines are now checked against the real run as well
  (`assets/demo/real-tools.txt`), and `make visuals` also renders `assets/social-preview.png`
  from the picture's spec.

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
