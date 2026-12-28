<p align="center">
  <img src="assets/icon.svg" alt="design-system-skills icon" width="96"/>
</p>

# Design System Skills

**Hold coding agents to your design system: a `DESIGN.md` they load, your real components, and scripts that check the code and the rendered page.**

[Quick start](#quick-start) · [Skills](#skills) · [How it works](#how-it-works) · [What is measured](#what-is-measured) · [Setup prompt](docs/setup-prompt.md)

[![CI](https://github.com/Paldom/design-system-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/Paldom/design-system-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![skills.sh](https://skills.sh/b/Paldom/design-system-skills)](https://skills.sh/Paldom/design-system-skills)

<p align="center">
  <img src="assets/how-it-works.png" alt="Brand material becomes a DESIGN.md backed by evidence; agents load it and build; code and page are checked, in five numbered steps" width="100%"/>
  <br/><sub>Steps 1 to 4 are stages of <code>design-md-setup</code>, step 5 is <code>follow-design-md</code>. The third skill, <code>ui-deslop</code>, is for pages with no design system.</sub>
</p>

Three [Agent Skills](https://agentskills.io) for teams whose coding agents ship generic or off-brand UI. With a prompt or a bare [`DESIGN.md`](https://github.com/google-labs-code/design.md), Google Labs' plain-text format for a visual identity, you can only hope the agent complies; here each setup step ends in a script that refuses a plausible wrong answer. Each skill is [measured](#what-is-measured) with and without it: `design-md-setup` passed 35 of 35 test runs, the same agent without it 24 of 35.

## What you get

- 🧾 **A `DESIGN.md` you can trust.** Every value names its source, and what nobody decided stays an open question.
- 🔌 **Agents that load it.** A pointer in `AGENTS.md`, and in a `CLAUDE.md` that does not import it, plus a skill file in your repo with the build steps.
- 🧩 **UI from your real components.** Design names are mapped to code and checked against the source.
- 🚦 **Checks that refuse a wrong answer.** A linter for the code, a gate when you ask for one, and a review that measures the rendered page against your tokens.
- 🧹 **Pages that stop looking generated.** Clutter, one-sided borders and repeated labels go; icons, gradients and glows stay, and no testimonial or number is invented.

## Quick start

You need Node.js for `npx`, an agent that reads Agent Skills (Claude Code, Codex, Cursor and others) and `python3` 3.10 or newer.

```bash
npx skills add Paldom/design-system-skills
```

Then name a skill, or describe the job. These are three separate jobs, one per skill: set up a `DESIGN.md` from the folder that holds your brand material, clean up a page, build a screen.

```text
/design-md-setup spec brand/
this landing page looks AI-generated, fix it
/follow-design-md add a team settings page
```

The first one writes `DESIGN.md` and an evidence ledger, runs its checker, and reports the decisions that are yours. On a small brand fixture the checker printed this, shortened here (your list depends on your sources and differs between runs). `unresolved` means nobody decided, `drift` that sources disagree, `observed` that the site does it and no guide says so:

```text
open for the owner (14):
  product.purpose [unresolved]
  colors.primary [drift] #0B5FFF | #0A58E6
  site.rounded [observed] 8px
  ... 11 more
0 error(s), 0 warning(s); 14 token(s), 24 rule(s)
```

<p align="center">
  <img src="assets/demo/demo.gif" alt="Terminal session: the agent loads design-md-setup, runs its checker, and reports a blue that differs between brand guide and site" width="720"/>
  <br/><sub>Illustrative session, compiled from <a href="assets/demo/demo.json">a storyboard</a>; nothing was executed. The prompt, the two tool calls shown, the checker's output and the reply are cut from <a href="assets/demo/real-session.txt">a real run</a>, shortened. The window around them, folder name included, is drawn.</sub>
</p>

| Other ways to install | Command |
| --- | --- |
| Specific agents | `npx skills add Paldom/design-system-skills -a claude-code -a codex` |
| GitHub CLI 2.90 or newer | `gh skill install Paldom/design-system-skills` |
| One skill, pinned to a release | `gh skill install Paldom/design-system-skills design-md-setup --pin v0.2.0` |
| Claude Code plugin | `/plugin marketplace add Paldom/design-system-skills`, then `/plugin install design-system-skills@design-system-skills` |

## Skills

| Skill | Use it when | What you get | Try |
| --- | --- | --- | --- |
| [`design-md-setup`](skills/design-md-setup/) | The brand lives in a brand book, a site or a Figma file, and agents cannot work from it | A `DESIGN.md` with a source for every value, tokens in the Design Tokens Community Group format (DTCG), a component map, the pointer that makes agents load it, a linter and a rendered-page check | `/design-md-setup spec brand/` |
| [`follow-design-md`](skills/follow-design-md/) | You build or change a screen in a repo that has a `DESIGN.md` or a design system | UI built from your tokens and real components, each colour in its stated role, gaps reported instead of invented | `/follow-design-md add a team settings page` |
| [`ui-deslop`](skills/ui-deslop/) | A page looks AI-generated and no design system governs it | The clutter gone (one-sided borders, packed cards, repeated labels, a new colour for every tag), decoration and real content kept, no testimonial or number invented | `/ui-deslop src/app/page.tsx` |

## How it works

`design-md-setup` has six stages, grouped here into four steps, each ending in a script that refuses a wrong result; step 5 is the daily work. The steps carry the numbers of the picture at the top. Keep the order: each later step reads files an earlier one wrote.

1. **[Required]** `spec` writes the `DESIGN.md` from what the brand has written down, `/design-md-setup spec brand/`, or checks one you already have, `/design-md-setup spec DESIGN.md`. It stops with the open questions, because which source governs and who the product is for are your decisions. Refused: a scale nobody declared, prose that contradicts a token, an audience nobody named.
2. **[Required]** `tokens` puts the tokens into DTCG 2025.10, and `map` matches design component names to code: `/design-md-setup tokens src/styles/tokens.css`, then `/design-md-setup map src/ui`. Refused: an alias flattened into a copy, an `em` coerced into pixels, an import or a prop that is not in the source.
3. **[Required]** `guidance` makes agents load it: `/design-md-setup guidance Acme` writes the pointer into `AGENTS.md`, and into a `CLAUDE.md` that does not import it, an import for Claude Code if you ask, and a skill file in your repo with the build steps. Refused: a palette restated in an instruction file, a command taken from a document.
4. **[Required]** `lint` audits the code: `/design-md-setup lint src`. Ask for a gate, and it puts the linter and one check command into your repo. Where the agent can drive a browser, `review` checks a page as rendered: `/design-md-setup review http://localhost:3000/checkout`. Refused: a raw colour, even after someone adds it to the tokens, and a review of a page nothing rendered. A new token name or a listed exception does pass, so review changes to the tokens and to `lint.json`. If either adds a check command, run step 3 again so the pointers name it.
5. **[Afterward]** Build day-to-day UI with `/follow-design-md`, and run `lint` and `review` from step 4 on what it builds. Use `/ui-deslop` on pages that have no design system behind them.

One paste-ready goal runs all of it with a gate per step and no git action: [docs/setup-prompt.md](docs/setup-prompt.md).

## When to use it

| Use it when | Look elsewhere when |
| --- | --- |
| Agents build UI in a repo that has brand material, tokens or components | You need a new visual identity. These skills document and enforce an existing one |
| A `DESIGN.md` exists and nobody checked it, or agents do not load it | You want built-in themes, steering commands or a live in-browser mode. [Hallmark](https://github.com/Nutlope/hallmark) ships fifty themes, [Impeccable](https://github.com/pbakaus/impeccable) two dozen commands and a live overlay |
| A generated page looks like every other generated page | You need an accessibility audit. The rendered check covers contrast, target size, reflow, alt text and control names, and nothing else |
| You want numbers before you adopt a skill | You need those numbers for another model. The [results](#what-is-measured) are for Claude Opus 5.5 and 5.6 only |

- The `DESIGN.md` format is alpha, and its specification is ahead of the [0.4.0 CLI](https://github.com/google-labs-code/design.md/releases/tag/0.4.0). Reports name the version a file was checked against.
- The file name is shared: [Shopify themes](https://shopify.dev/docs/storefronts/themes/agentic-workflows/design-md) use it for free-form notes, [Kiro](https://kiro.dev/docs/specs/) and [OpenSpec](https://github.com/Fission-AI/OpenSpec) for architecture. The skills tell a visual spec from those and leave them alone.
- The linter reads source text, so a clean result is not proof. It does not see stock Tailwind colours such as `bg-blue-600`, named colours or `oklch()`. `review` compares the colours a browser rendered instead.
- The rendered-page check was tried in headless Chromium only.
- What `ui-deslop` calls a fault rests on published audits, one maintainer's ratings of 122 before/after pairs and three designers' lists. Your own design system always wins over it.
- This is version 0.2.0, an early release: [CHANGELOG.md](CHANGELOG.md).

## Why a DESIGN.md alone is not enough

A `DESIGN.md` holds design tokens in YAML and the reasons in Markdown. It pulls drafts toward the brand: Vercel counted [39 known failures on six pages with its file and 91 without](https://vercel.com/blog/how-our-agents-build-on-brand-pages-with-design-md). The published tests are small, each from one team, and they show what the file alone leaves open:

| What tests and audits of the format show | What the skills do about it |
| --- | --- |
| A token gives a colour's value, not where it goes. The [specification](https://github.com/google-labs-code/design.md/blob/main/docs/spec.md) leaves that to the prose, which the official linter [does not read](https://www.jpkc.com/db/en/blog/design-md/) | `spec` wants a role for each colour or an open question, and reports prose that contradicts a token. `follow-design-md` uses a colour only in its role |
| Most coding agents do not load the file unprompted. Claude Code reads it only when [`CLAUDE.md`, or `AGENTS.md` where there is no `CLAUDE.md`](https://code.claude.com/docs/en/memory), imports or points at it | `guidance` writes the pointer where the agents look |
| The file does not bring the components. In [Atlassian's test](https://www.atlassian.com/blog/how-we-build/atlassians-design-md-is-here-what-we-learned-testing-portable-design-context-in-practice), which Atlassian calls not conclusive, agents were more likely to rebuild components that exist | `map` records the code component behind each design name, and `follow-design-md` builds from it |
| The format describes a look, not the product or a way of working. [Vercel's own file](https://vercel.com/design.md) wraps its visual system in a way of working | `spec` records what the product is and who uses it. `guidance` writes the build steps and eight rules that hold for any brand |
| Nothing looks at the page. A rendered check is [an open proposal](https://github.com/google-labs-code/design.md/issues/181), feedback from screenshots raised [an agent's appearance score](https://arxiv.org/abs/2509.22644) from 3.0 to 3.9, and [none of 90 agent-built sites](https://arxiv.org/abs/2611.29822) was fully accessible | `review` measures what a browser rendered against the tokens. It keeps what was judged by eye apart, because vision models [flag 18% to 62% of clean screens](https://arxiv.org/abs/2611.10234) |

Most public files leave the tokens out: [78.1% of 1,162 files in public repositories had no YAML](https://dev.to/dotcomjack/designmd-files-against-the-official-linter-1162-checked-3lc3). `spec` treats a file from a public collection as an observation, not a rule, unless the brand published it.

## What is measured

Each skill was run against a real agent with and without it. Loading is judged on sealed prompts, written in a separate session and never opened by the one that edits the skill.

| Skill | Passed without the skill | Passed with it | Difference in pass rate | Loaded on sealed prompts it should handle | Wrongly loaded on sealed near-misses |
| --- | --- | --- | --- | --- | --- |
| `design-md-setup` | 24 of 35 | **35 of 35** | +31 points (95% interval +15 to +48) | 8 of 8 | 0 of 8 |
| `follow-design-md` | 28 of 35 | **35 of 35** | +20 points (95% interval +6 to +36) | 8 of 8 | 0 of 8 |
| `ui-deslop` | 32 of 35 | **33 of 35** | +3 points (95% interval -11 to +17), no measured effect | 8 of 8 | 0 of 8 |

<sub>Case runs passed, five per case with and without the skill, graded by scripts · the interval treats runs as independent, so it is too narrow if anything · outcomes of the first two skills on Claude Opus 5.5 in Claude Code 2.1.322, 5 December 2026; <code>ui-deslop</code> and all loading on Claude Opus 5.6 in Claude Code 2.1.357, 28 December 2026 · records in each skill's <code>evals/evidence.jsonl</code> · method in <a href="docs/evals.md">docs/evals.md</a></sub>

What the numbers do not show:

- **`ui-deslop` shows no gain on the newest model.** Opus 5.6 passes 32 of 35 runs alone and 33 with the skill. On Opus 5.5, version 0.1.0 had passed 24 of 25 against 15, with tests that still counted a coloured glow as a fault. What differs now is taste, which the tests do not grade: on the dashboard case all five runs without the skill removed the gradient headline and the glow, all five with it kept them.
- **The tests are small and ours.** Five to seven fixture cases per skill, written alongside it and not sealed. Each gain comes from two or three of them, and the `ui-deslop` case with a brand file went from 5 of 5 to 4.
- **Results move between runs.** On Opus 5.5, `follow-design-md` measured no effect in both of its first runs; the two cases that carry most of its gain were added the next day. An earlier run loaded it on 7 of 8 sealed prompts.
- **Loading depends on the prompt.** On the repo's own unsealed prompts, `design-md-setup` loaded on 60 of 65 and `follow-design-md` on 16 of 18. The sealed set of `ui-deslop` is new: the one before, used five times while its description was reworded, still had one near-miss of 8 that loaded it.
- **The script behind `review` shows no measured gain.** On finished snapshots the model compares by hand just as accurately, and taking the snapshot in a browser is not measured.

## Repository structure

```
skills/           # the three skills: SKILL.md, evals/, scripts/, references/
docs/             # setup prompt, eval method, authoring guide, README standard, visuals
assets/           # icon, overview picture and demo with their sources, social preview
scripts/          # the gate: validator, eval scorer, live-eval harness, visuals pipeline
skills.sh.json    # groupings for the skills.sh page
.claude/          # hooks and the bundled add-skill / publish-repo skills
.claude-plugin/   # plugin and marketplace manifests
.local/           # gitignored working area
```

Agent instructions are in [AGENTS.md](AGENTS.md). `make check` runs the full gate, `make hooks` installs the commit-time layer, and CI runs the gate on every PR. [docs/visuals.md](docs/visuals.md) says how `make visuals` regenerates the picture, the demo and the social card from their sources.

## Contributing and support

Contributions are welcome: [CONTRIBUTING.md](CONTRIBUTING.md) has the skill-proposal process and the PR checklist, and the [Code of Conduct](CODE_OF_CONDUCT.md) applies. Questions go to [SUPPORT.md](SUPPORT.md), bugs and proposals to the [issue templates](../../issues/new/choose), security problems privately as [SECURITY.md](SECURITY.md) describes.

## License

[MIT](LICENSE) © 2026 Paldom

<!-- attribution:start -->
---

[![Built with skillskit](https://img.shields.io/badge/built%20with-skillskit-F5A623)](https://github.com/Paldom/skillskit)

Scaffolded with [skillskit](https://github.com/Paldom/skillskit) — eval-first Agent
Skills tooling. This line is yours to delete; nothing checks for it.
<!-- attribution:end -->
