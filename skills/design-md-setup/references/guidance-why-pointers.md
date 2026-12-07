# Why the guidance is a pointer block and a template

What the generated files contain, how each agent finds them, and the published
evidence behind each choice. The figures are vendors' own tests on their own
tasks: they say what to try, not what you will measure.

**Contents:** [The artifacts](#the-artifacts) · [How each agent loads a DESIGN.md](#how-each-agent-loads-a-designmd) · [How agents find them](#how-agents-find-them) ·
[Why an always-loaded pointer](#why-an-always-loaded-pointer) ·
[Why pointers instead of values](#why-pointers-instead-of-values) ·
[Why a fixed template](#why-a-fixed-template-with-validated-slots) ·
[Why a procedure and a short list for any brand](#why-a-procedure-and-a-short-list-for-any-brand) ·
[What the check enforces](#what-the-check-enforces) · [Sources](#sources)

## The artifacts

| File | Loaded | Holds |
| --- | --- | --- |
| The marked block in `AGENTS.md`, between `design-system:start` and `design-system:end` | on every task | Six lines: UI work follows the design system; read the spec and the project skill first. With `--import`, one more line that imports the spec |
| The same block in `CLAUDE.md`, only when that file exists and does not import `AGENTS.md` | on every task | The identical block |
| `<skills-dir>/<brand>-design-system/SKILL.md` | when the task is UI work | The sources of truth as paths, which source wins, the build steps (the product first, then lookup, then the gap rule), eight rules that hold for any brand, and what to run and look at before finishing |

None of them holds a colour, a size or a prop list of the brand.

## How each agent loads a DESIGN.md

The specification defines the content of the file, not a load path, and the
catalogues that say agents pick the file up automatically are wrong for the
agents below. Checked against each vendor's documentation on 2026-12-05.

| Agent | What it loads by itself | How the spec gets in |
| --- | --- | --- |
| Claude Code | `CLAUDE.md`; by default `AGENTS.md` only when no `CLAUDE.md` exists (a setting loads both, and versions before 2.1.277 do not read `AGENTS.md` directly) | The block in `CLAUDE.md` points at the spec. A line containing `@DESIGN.md` outside a code span imports the whole file at session start (imports nest four deep and resolve from the importing file) |
| Codex | `AGENTS.md` files from the repository root down to the working directory, 32 KiB for all of them together by default | The block in `AGENTS.md`. No import is documented: a pointer is all it can carry, and it has to fall inside that budget |
| Other agents that read `AGENTS.md` (Cursor, GitHub Copilot's coding agent and more) | `AGENTS.md` | The block in `AGENTS.md`. Cursor can also attach the file from a project rule; that is the owner's to add. An agent set up to read only its own file needs the block in that file (`--agents-file`) |

An import does not make the spec cheaper: imported files load together with
the file that imports them, and Claude Code's own guidance is to keep an
instruction file under about 200 lines because longer ones are followed less
well. That is why the import is optional, and why the script caps it at
32 KiB. The cap is this tool's choice, borrowed from Codex's budget; Claude
Code itself sets none.

## How agents find them

- **AGENTS.md** is plain Markdown at the repository root, read by Codex,
  Cursor, GitHub Copilot's coding agent, Gemini CLI and many others. With
  several files, the one closest to the edited file wins; in a monorepo run
  the tool with `--root` set to the package that owns the UI.
- **Claude Code** reads `AGENTS.md` by itself only when the working directory
  and the folders above it hold none of its own instruction files
  (`CLAUDE.md`, `CLAUDE.local.md`, `.claude/CLAUDE.md`). Where a `CLAUDE.md` exists, the pointer has to be in
  it, or it has to import `AGENTS.md`. The tool writes the block into
  `CLAUDE.md` instead of adding an import, so it changes nothing else about
  what Claude loads.
- **Project skills** load from the directory the harness uses:
  `.claude/skills` for Claude Code, `.agents/skills` as the shared convention
  used elsewhere. The block names the skill file by path, so an agent that
  does not load skills can still open it.

## Why an always-loaded pointer

Vercel evaluated Next.js coding tasks with a skill installed. In 56% of the
runs the agent never called it, and the pass rate was the same as with no
skill at all (53%). Explicit instructions to use it reached 79%; a compact
docs index in `AGENTS.md` reached 100%. That is one vendor and one task
family. What carries over is the mechanism: a skill nobody loads does
nothing, and a short pointer that is always present is the cheapest fix.
Whether it works in your repository is something only a fresh session there
can show.

## Why pointers instead of values

- A value written in two places drifts. The division of labour practitioners
  converged on: `AGENTS.md` holds the constant constraint, `DESIGN.md` holds
  the value and its reason, a skill holds the repeatable steps and reads the
  spec instead of copying from it.
- A prose file cannot carry a component library. Atlassian measured its own
  `DESIGN.md` conveying about 30% of its design-system context against about
  80% for its skill and MCP server, with more components rebuilt from scratch
  in the file-only condition. Guidance has to lead to the real components and
  tokens.
- Mature systems version guidance with the thing it describes: Porsche ships
  its skills inside the component packages so they are released together;
  Siemens iX has its skill read documentation matched to the installed
  version.

## Why a fixed template with validated slots

Instruction files are run, in effect, by every later agent session. A
security research note on instruction-file poisoning recommends treating them
as code, because an agent following a poisoned file is working as designed.
Brand documents and design files are untrusted input, so the generator:

- fills a fixed template with a brand name (letters, digits and a few
  punctuation marks), repository-relative paths that must exist and stay
  inside the root, and the names of scripts or Makefile targets the
  repository already defines;
- accepts no free-form command, because a command named in an instruction
  file is run by every session that follows it;
- writes nothing at all when any slot fails validation;
- reads nothing out of the spec, the tokens or the component map into its
  output;
- reports spec lines that read as instructions to a tool by line number
  only, so the owner can remove them at the source.

The value of generating is consistency: the same inputs give the same bytes,
a refresh replaces the block in place, and a check can tell a hand edit from
the template. The owner reviews the resulting diff like any other code change.

## Why a procedure and a short list for any brand

A `DESIGN.md` says what one brand looks like. The order of work is not in
it, and neither is what every screen owes its users whatever the brand.
Design skills that go beyond the file add exactly those two things. So does
the one owner's file with published numbers behind it: Vercel's is mostly an
order of work in four passes that starts with the audience's job, a list of
generated-design reflexes to reject, and an inspection pass. The generated
project skill carries both, the same text in every project:

- **The product before the pixels.** The first step sends the agent to the
  Overview: what the product is, who uses it, which real material exists.
  In a test with one brief and five generated drafts, three carried an
  invented testimonial. An agent told what exists has less to invent.
- **Eight rules for any brand**: one main action, contrast, states, focus
  and target size, reflow at 320 CSS px, real content, document structure,
  reduced motion. They cover what one published design skill refuses to
  ship under any brand: invented facts, a phone layout that breaks, poor
  contrast, no visible focus, motion that ignores the user's setting. Most
  rest on a WCAG 2.2 criterion and can be checked.
- **A look at the rendered page before finishing**, with the measured check
  named when the repository has it. A study of 90 agent-built websites found
  none fully accessible, with contrast the most common failure.

The list is short on purpose. Rules cost something: in that study, skills
that told the agent about accessibility raised those scores and lowered
functional correctness. Rules of taste (which type scale, how much shadow)
are the brand's and live in the `DESIGN.md`. A catalogue of generic AI
patterns is a separate check with its own false positives, and is not
copied into every project.

## What the check enforces

- Skill `name` equals its folder name. `description` is one line (this tool's
  rule; the Agent Skills specification's limit is 1024 characters).
- The skill stays under 150 lines; the specification asks for under 500.
- Exactly one marked block in `AGENTS.md`, and in `CLAUDE.md` when that file
  would otherwise hide `AGENTS.md` from Claude Code.
- No colour, pixel or rem value in a generated file. The rules for any
  brand are written without one.
- Every path a generated file names exists.

## Sources

- Vercel's evaluation of installed skills against an index in `AGENTS.md`: https://vercel.com/blog/agents-md-outperforms-skills-in-our-agent-evals
- Atlassian, testing DESIGN.md against its skill and MCP server: https://www.atlassian.com/blog/how-we-build/atlassians-design-md-is-here-what-we-learned-testing-portable-design-context-in-practice
- Clearly Design on which rules belong in which of the three files: https://clearly.design/resources/agents-md-vs-design-md-vs-skill-md
- Porsche Design System skills: https://designsystem.porsche.com/v4/skills/introduction/general/
- Siemens iX agent skill: https://ix.siemens.io/docs/home/agent-skill
- Cloud Security Alliance, research note on agent instruction-file poisoning (October 2026): https://labs.cloudsecurityalliance.org/research/csa-research-note-agent-instruction-file-poisoning-20261027/
- Claude Code, how `AGENTS.md`, `CLAUDE.md` and `@` imports are loaded: https://code.claude.com/docs/en/memory
- Codex, how `AGENTS.md` files are found and the 32 KiB default: https://learn.chatgpt.com/docs/agent-configuration/agents-md
- The specification defines content, not a load path: https://www.jpkc.com/db/en/blog/design-md/
- Kopf und Stift, one brief and five generated drafts (November 2026): https://kopfundstift.de/ki-slop/
- Hallmark, rule tiers and the floor: https://github.com/Nutlope/hallmark
- Huq et al., accessibility of 90 agent-built websites (November 2026): https://arxiv.org/abs/2611.29822
- Vercel's own file: https://vercel.com/design.md
- Agent Skills specification: https://agentskills.io/specification
- AGENTS.md: https://agents.md
