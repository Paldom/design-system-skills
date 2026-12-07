<p align="center">
  <img src="assets/icon.svg" alt="design-system-skills icon" width="96"/>
</p>

# Design System Skills

**Hold coding agents to your design system: a `DESIGN.md` they load, your real components, and scripts that check the code and the rendered page.**

[Quick start](#quick-start) · [Skills](#skills) · [How it works](#how-it-works) · [What is measured](#what-is-measured) · [Setup prompt](docs/setup-prompt.md)

[![CI](https://github.com/Paldom/design-system-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/Paldom/design-system-skills/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![skills.sh](https://skills.sh/b/Paldom/design-system-skills)](https://skills.sh/Paldom/design-system-skills)

> 📂 **Brand book, site or Figma export** → 📄 **`design-md-setup`: a `DESIGN.md` agents load** → 🤖 **`follow-design-md`: UI from your components** → ✅ **code and page checked**

Three [Agent Skills](https://agentskills.io) for teams whose coding agents ship generic or off-brand UI. With a prompt or a bare [`DESIGN.md`](https://github.com/google-labs-code/design.md) you can only hope the agent complies; here each setup step ends in a script that refuses a plausible wrong answer. Each skill is [measured](#what-is-measured) with and without it: `design-md-setup` passed 35 of 35 test runs, the same agent without it 24 of 35.

## What you get

- 🧾 **A `DESIGN.md` you can trust.** Every value names its source, and what nobody decided stays an open question.
- 🔌 **Agents that load it.** A pointer in `AGENTS.md` and `CLAUDE.md`, plus a skill file in your repo with the build steps.
- 🧩 **UI from your real components.** Design names are mapped to code and checked against the source.
- 🚦 **Checks that refuse a wrong answer.** A lint gate for the code, and a review that measures the rendered page against your tokens.
- 🧹 **Pages that stop looking generated.** The known signs of generated design are removed (eyebrow labels, hero pills, glows), and no testimonial or number is invented.

## Quick start

You need Node.js for `npx`, an agent that reads Agent Skills (Claude Code, Codex, Cursor and others) and `python3` 3.10 or newer. The bundled scripts use the standard library only.

```bash
npx skills add Paldom/design-system-skills
```

Then call a skill by name, or ask in plain words. Naming a skill always loads it; a plain request loads the skill whose description it matches. `brand/` stands for the folder that holds your brand material.

```text
/design-md-setup spec brand/
this landing page looks AI-generated, fix it
/follow-design-md add a team settings page
```

The first one writes `DESIGN.md` and an evidence ledger, runs its checker, and reports the decisions that are yours. On a small brand fixture the checker printed this, shortened here (your list depends on your sources and differs between runs):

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
  <br/><sub>Illustrative session, compiled from <a href="assets/demo/demo.json">a storyboard</a>. Nothing was executed: the prompt, the checker's output and the reply are cut from <a href="assets/demo/real-session.txt">a real run</a> of the skill.</sub>
</p>

Other ways to install:

| With | Command |
| --- | --- |
| Specific agents | `npx skills add Paldom/design-system-skills -a claude-code -a codex` |
| GitHub CLI 2.90 or newer | `gh skill install Paldom/design-system-skills` |
| One skill, pinned to the first release | `gh skill install Paldom/design-system-skills design-md-setup --pin v0.1.0` |
| Claude Code plugin | `/plugin marketplace add Paldom/design-system-skills`, then `/plugin install design-system-skills@design-system-skills` |

## Skills

| Skill | Use it when | What you get | Try |
| --- | --- | --- | --- |
| [`design-md-setup`](skills/design-md-setup/) | The brand lives in a brand book, a site or a Figma file, and agents cannot work from it | A `DESIGN.md` with a source for every value, tokens in the Design Tokens Community Group format (DTCG), a component map, the pointer that makes agents load it, a lint gate and a rendered-page check | `/design-md-setup spec brand/` |
| [`follow-design-md`](skills/follow-design-md/) | You build or change a screen in a repo that has a `DESIGN.md` or a design system | UI built from your tokens and real components, each colour in its stated role, gaps reported instead of invented | `/follow-design-md add a team settings page` |
| [`ui-deslop`](skills/ui-deslop/) | A page looks AI-generated and no design system governs it | The measured tells removed (eyebrow labels, hero pills, glows, icon-tile grids), real content kept, no testimonial or number invented | `/ui-deslop src/app/page.tsx` |

`design-md-setup` works in six stages. Name one, or describe the job:

| Stage | Ask it when | Its script refuses |
| --- | --- | --- |
| `spec` | You need a `DESIGN.md` from a brand book, a site or a Figma export, or you want one checked | A scale nobody declared, prose that contradicts a token, an audience nobody named |
| `tokens` | Tokens live in the `DESIGN.md`, CSS variables, a Tailwind theme or old JSON, and should be DTCG 2025.10 | An alias flattened into a copy, an `em` coerced into pixels |
| `map` | Design and code call components different things, or nobody knows which props are real | An import or a prop that sounds right and is not in the source |
| `guidance` | Agents do not load the `DESIGN.md`, or have no procedure to build by | A palette restated in an instruction file, a command taken from a document |
| `lint` | A codebase, a diff or a PR should be checked for hardcoded values and deprecated components | A lint made green by adding the offending value |
| `review` | A page runs and you want it checked as the browser renders it | A review of a page nothing rendered |

## How it works

```mermaid
flowchart LR
    accTitle: From brand material to UI built by a DESIGN.md and checked against it
    accDescr: The spec stage turns brand material into a DESIGN.md that an evidence ledger backs. The tokens and map stages put the tokens into DTCG and match its component names to code, and the guidance stage makes the coding agent load it. The agent builds the UI with follow-design-md, and lint and review check that UI against the tokens and the map.
    brand(["Brand material"]) -- "1 spec" --> design["DESIGN.md"]:::focus
    ledger[("Evidence ledger")] -. "evidence for" .-> design
    design -- "2 tokens, map" --> tokens["Tokens, component map"]
    design -- "3 guidance" --> agent["Coding agent"]
    tokens -- "4 lint, review" --> ui(["UI code and page"])
    agent -- "5 follow-design-md" --> ui
    classDef focus fill:#FFE27A,stroke:#232F3E,color:#232F3E
```

A `DESIGN.md` changes what an agent builds only when it is written from evidence, loaded, built from and checked. The numbers on the arrows are the steps below. Keep the order: each step reads files an earlier step wrote.

1. **[Required]** Write the `DESIGN.md` from what the brand has written down: `/design-md-setup spec brand/`. It stops with the open questions, because which source governs and who the product is for are your decisions. A file you already have is checked the same way: `/design-md-setup spec DESIGN.md`.
2. **[Required]** Get the tokens into DTCG 2025.10, then map design component names to code: `/design-md-setup tokens src/styles/tokens.css` and `/design-md-setup map src/ui`. With no token source in code, `tokens` converts what the `DESIGN.md` declares. `map` checks every import and prop against the source.
3. **[Required]** Make agents load it: `/design-md-setup guidance Acme` writes the pointer into `AGENTS.md` and `CLAUDE.md`, plus a skill file in your repo with the build steps. Ask for the import if Claude Code should carry the whole file in every session.
4. **[Required]** Check the result: `/design-md-setup lint src` audits the code and turns the audit into a gate. Where the agent can drive a browser, `/design-md-setup review http://localhost:3000/checkout` also checks a page as the browser renders it. When either adds a check command, run step 3 again so the pointers name it.
5. **[Afterward]** Build day-to-day UI with `/follow-design-md`, and use `/ui-deslop` on pages that have no design system behind them. The gate and the review from step 4 then check what it builds.

One paste-ready goal runs all of it with a gate per step and no git action: [docs/setup-prompt.md](docs/setup-prompt.md).

## Why a DESIGN.md alone is not enough

[`DESIGN.md`](https://github.com/google-labs-code/design.md) is Google Labs' plain-text format for a visual identity: design tokens in YAML, the reasons in Markdown. It pulls drafts toward the brand: Vercel counted [39 known failures on six pages with its file and 91 without](https://vercel.com/blog/how-our-agents-build-on-brand-pages-with-design-md). The published tests are small and each comes from one team, and they show what the file alone leaves open:

| What the format's tests and audits show | What the skills do about it |
| --- | --- |
| A token gives a colour's value, not where it goes: the [specification](https://github.com/google-labs-code/design.md/blob/main/docs/spec.md) leaves that to the prose, and the official linter does not read the prose. With every hex in the example's prose swapped for a wrong one, [it reported nothing](https://www.jpkc.com/db/en/blog/design-md/) | `spec` wants a role for each colour, or an open question, and its checker reports prose that contradicts a token. `follow-design-md` uses a colour only in its role |
| No agent loads the file unprompted. The format says what the file contains, [not how an agent finds it](https://www.jpkc.com/db/en/blog/design-md/), and Claude Code reads it only when [`CLAUDE.md` imports or points at it](https://code.claude.com/docs/en/memory) | `guidance` writes a pointer into `AGENTS.md` and `CLAUDE.md`, with an optional import |
| The file does not bring the components. In [Atlassian's test](https://www.atlassian.com/blog/how-we-build/atlassians-design-md-is-here-what-we-learned-testing-portable-design-context-in-practice) it used about twice the tokens of the on-demand server and left agents more likely to rebuild components that exist. Atlassian calls the result not conclusive | `map` records the code component behind each design name. `follow-design-md` builds from the real components |
| The format describes a look, not the product or a way of working. [Vercel's own file](https://vercel.com/design.md) is mostly an order of work and a list of generated-design reflexes to reject, and [Hallmark](https://github.com/Nutlope/hallmark) refuses five things whatever the brand, invented facts and poor contrast among them | `spec` records what the product is and who uses it. `guidance` writes the build steps and eight rules for any brand into the project's own skill |
| Nothing looks at the page. A rendered check is [an open proposal](https://github.com/google-labs-code/design.md/issues/181). Feedback from screenshots and GUI tests raised [a website-building agent's](https://arxiv.org/abs/2509.22644) appearance score from 3.0 to 3.9, and in [one study](https://arxiv.org/abs/2611.29822) none of 90 agent-built websites was fully accessible. A model's eye alone is not enough: vision models flagged [18% to 62% of clean screens](https://arxiv.org/abs/2611.10234) | `review` measures what a browser rendered against the tokens, and keeps what was judged by eye apart from it |

Most public files are a third party's reading of a site: [78.1% of 1,162 registry files had no YAML tokens](https://dev.to/dotcomjack/designmd-files-against-the-official-linter-1162-checked-3lc3). `spec` can check a file you were handed with no other source, and treats it as an observation, not a rule.

## What is measured

Each skill was run against a real agent, with it and without it. Loading is judged on sealed prompts, written in a separate session and never opened by the one that edits the skill.

| Skill | Passed without the skill | Passed with it | Difference in pass rate | Loaded on sealed prompts it should handle | Loaded on sealed near-misses |
| --- | --- | --- | --- | --- | --- |
| `design-md-setup` | 24 of 35 | **35 of 35** | +31 points (95% interval +15 to +48) | 8 of 8 | 0 of 8 |
| `follow-design-md` | 28 of 35 | **35 of 35** | +20 points (95% interval +6 to +36) | 8 of 8 | 0 of 8 |
| `ui-deslop` | 15 of 25 | **24 of 25** | +36 points (95% interval +13 to +56) | 8 of 8 | 0 of 8 |

<sub>Case runs passed, five runs per case with and without the skill, graded by deterministic checks · the interval treats runs as independent, so it is if anything too narrow · Claude Code 2.1.322, Claude Opus 5.5 · 5 and 6 December 2026 · records in each skill's <code>evals/evidence.jsonl</code> · method in <a href="docs/evals.md">docs/evals.md</a></sub>

Each gain comes from a few cases. Runs passed of 5, without → with the skill; the last column is loading when the skill is not named, on the repo's own unsealed prompts:

| Skill | Cases that gain | Cases that pass either way | Loaded unnamed |
| --- | --- | --- | --- |
| `design-md-setup` | `spec` 0 → 5, `guidance` 0 → 5, `tokens` 4 → 5 | `map`, `lint`, `review` and the check of an existing `DESIGN.md` | 51 of 65. Most misses name neither a `DESIGN.md` nor a design system |
| `follow-design-md` | A notice that must not take the brand colour 1 → 5, a pricing section where radii and shadows are undecided 3 → 5, a repo with no written guide 4 → 5 | Four cases about reusing existing components: Opus 5.5 does that unaided on fixtures this small | 14 of 18. The misses name a UI kit, a component folder, a library or "the design spec file" |
| `ui-deslop` | A real business's homepage 0 → 5, a new page that must not look generated 0 → 5 | A dashboard component and a café page. A page with its own `DESIGN.md` passed 5 without and 4 with | 10 of 10 |

What else the numbers do not show:

- The `review` case hands the agent finished snapshots, which the model compares by hand as well as the script does. What the stage adds on a live page, taking the snapshot in a browser, is not measured: the harness has no browser.
- Single cases move between runs. Without the skill, the case that checks an existing `DESIGN.md` passed 3, then 2, then 5 of 5 in one night, and the three gaining cases of `follow-design-md` stood at 3, 4 and 1 earlier that day.
- `design-md-setup` is on its third description. The first loaded on 1 of 8 sealed near-misses, and the bar is none; the second and third passed on the same sealed set. After the third, the other two skills were re-measured on routing only, `ui-deslop` on a fresh sealed set, because its first had reached the limit of five verdicts.
- Four `design-md-setup` records do not count. A usage limit cut two runs off, and two runs made while the `review` case was being written overstate the gain (+47 and +57 points) through faulty checks, since fixed.
- The outcome cases are written alongside the skill and are not sealed. On 4 December `follow-design-md` measured no effect in two of three runs on its first four and five cases; the notice and pricing cases, which carry most of its gain, were added the next day.
- One model, small fixtures, five to seven cases per skill. `make live` reruns them and appends to the same records.

## When to use it

| Use it when | Look elsewhere when |
| --- | --- |
| Agents build UI in a repo that has brand material, tokens or components | You need a new visual identity. These skills document and enforce an existing one and never design a palette or a scale |
| A `DESIGN.md` exists and nobody checked it, or agents do not load it | You want a taste skill with built-in themes, steering commands or a live in-browser mode. [Hallmark](https://github.com/Nutlope/hallmark) ships fifty themes, [Impeccable](https://github.com/pbakaus/impeccable) two dozen commands and a live overlay |
| A generated page looks like every other generated page | You need an accessibility audit. The rendered check covers contrast, target size, reflow, alt text and control names, and nothing else |
| You want numbers before you adopt a skill | You need those numbers for another model. The skills install in other agents, but they are measured on Claude Opus 5.5 |

Limits worth knowing:

- The `DESIGN.md` format is alpha, and its specification is ahead of the [0.4.0 CLI](https://github.com/google-labs-code/design.md/releases/tag/0.4.0). Reports name the version a file was checked against, and the official linter is optional and pinned.
- The file name is shared. [Shopify themes](https://shopify.dev/docs/storefronts/themes/agentic-workflows/design-md) use it for free-form notes, [Kiro](https://kiro.dev/docs/specs/) and [OpenSpec](https://github.com/Fission-AI/OpenSpec) for technical architecture. `design-md-setup` and `follow-design-md` tell a visual spec from those and leave them alone.
- The rendered-page check needs a browser tool the agent can drive, and was tried in headless Chromium only.
- This is version 0.1.0, the first release. What changed is in [CHANGELOG.md](CHANGELOG.md).

## Repository structure

```
skills/                  # the three skills, one folder each (SKILL.md + evals/ + scripts/ + references/)
docs/                    # setup prompt, how the visuals are made, authoring guide, eval method, README standard
assets/                  # icon, demo GIF with its storyboard and the real run it is cut from
scripts/                 # the gate: validator, eval scorer, live-eval harness, visuals pipeline, self-checks
skills.sh.json           # skills.sh repo-page customization (groupings)
.claude/                 # agentic dev setup: hooks + bundled add-skill / publish-repo skills
.claude-plugin/          # plugin + marketplace manifests (makes this repo installable)
.local/                  # gitignored working area: sources, research, PROMPT.md
```

Agent instructions live in [AGENTS.md](AGENTS.md). `make check` runs the full gate, `make hooks` installs the commit-time layer, and CI runs the gate on every PR. For contributors, [docs/skill-authoring.md](docs/skill-authoring.md) is the eval-first workflow, [docs/readme-standard.md](docs/readme-standard.md) the shape of this README, and [docs/visuals.md](docs/visuals.md) how `make visuals` regenerates the demo from the source beside it.

## Contributing and support

Contributions are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) has the skill-proposal process, the authoring workflow and the PR checklist, and the [Code of Conduct](CODE_OF_CONDUCT.md) applies. Questions go to [SUPPORT.md](SUPPORT.md) first. File a bug or propose a skill through the [issue templates](../../issues/new/choose). Report a security problem privately, the way [SECURITY.md](SECURITY.md) describes.

## License

[MIT](LICENSE) © 2026 Paldom

<!-- attribution:start -->
---

[![Built with skillskit](https://img.shields.io/badge/built%20with-skillskit-F5A623)](https://github.com/Paldom/skillskit)

Scaffolded with [skillskit](https://github.com/Paldom/skillskit) — eval-first Agent
Skills tooling. This line is yours to delete; nothing checks for it.
<!-- attribution:end -->
