# How the README visuals are made

The README is visual in its own language: a flow line, tables, numbered
steps, one Mermaid diagram. Numbers stay text. One image is generated, the
terminal demo, from a source file that sits beside it. Nothing here is a
dependency of the skills: the tools are authoring-time skills, and the files
in `assets/` are what ships.

```bash
make visuals         # regenerate the demo, lint the diagram
make visuals-check   # verify; part of `make check`, needs no extra tool
```

| Visual | Where in the README | Source | Made or checked with |
| --- | --- | --- | --- |
| The whole in one line | Under the badges | the line itself | `readme-author` ([github-skills](https://github.com/Paldom/github-skills)) |
| Terminal demo (the one that moves) | Quick start, after the first command | `assets/demo/demo.json`, compiled to `demo.cast` and rendered to `demo.gif`; cut from `real-output.txt` and `real-session.txt` beside it | `cast-storyboard`, then `agg` as `cast-render` prescribes ([terminaltor](https://github.com/Paldom/terminaltor)) |
| How-it-works diagram | How it works, above its numbered steps | the `mermaid` block in the README | `mermaid-draw`, linted with `mermaid_lint.py` of `diagram-review` ([diagram-skills](https://github.com/Paldom/diagram-skills)) |
| Results | What is measured | the table itself | checked against the evidence records |
| Icon | First block | the icon pipeline named in [readme-standard.md](readme-standard.md) | [icon-designer-skills](https://github.com/Paldom/icon-designer-skills) |

The README follows `readme-author` and this repository's own
[readme-standard.md](readme-standard.md). That skill takes text first, then
Mermaid, then an image, and the diagram skills send a README to Mermaid too.

## One pipeline

`scripts/render_visuals.py` is the only place that knows which file is made
from which source and in which theme. `make visuals` lints the README's
Mermaid block, compiles the storyboard and renders the GIF. It needs the two
skill sets and the binary `agg` (`gifsicle` if present); it looks for the
skills in `$VISUAL_SKILLS_DIR`, in checkouts next to this repository, then
where skills are installed, and names what is missing.

`make visuals-check` writes nothing and needs none of them. It fails when:

- the README shows an image this pipeline has no source for, or does not show
  the demo;
- a line of the demo's output is not in the real output it claims to quote, or
  an elision hides a different number of lines than it says;
- the demo's prompt adds or moves a word of the real prompt, or its reply holds
  a phrase the real reply does not;
- the README's results table or a count in its pitch differs from the latest
  outcome record in a skill's `evals/evidence.jsonl`;
- the committed cast is not what the storyboard compiles to (checked when
  `cast-storyboard` is installed).

## One theme

Every visual uses `studio`, the built-in look of the diagram skills: a cool
grey canvas (`#EEEFF4`), ink text (`#232F3E`), one highlight. The terminal
demo is rendered in that palette, with the amber `#B7791F` as its highlight,
because the pale yellow does not carry text on the canvas. The Mermaid
diagram highlights one node, `DESIGN.md`, in the theme's yellow behind ink,
and leaves everything else to GitHub's light or dark theme. The palette is
one constant in the script.

## The demo is mocked

`assets/demo/demo.json` is a storyboard. Compiling it executes nothing: no
agent runs, no quota is spent, and the result is the same bytes every time.
Mocked is not invented. Everything on screen except the frame and the tool
names is cut from one real run of `design-md-setup`, on the brand-material
fixture of the skill's first eval case:

- the output block from `assets/demo/real-output.txt`, what the skill's checker
  printed, with elisions that count the hidden lines (the README's own output
  block quotes the same file and marks its one elision by hand);
- the prompt and the reply from `assets/demo/real-session.txt`, which holds the
  real prompt on its first line and the agent's full answer below it. The
  prompt is the real one with words left out, and it keeps the request for the
  open decisions, because the reply shown answers it; the reply is a heading
  and a sentence of the answer.

The check above holds the storyboard to both files. The checker's command is
shown without its folder and without its `--ledger` flag.
When the skill's output changes, run it again, replace the two files, and
change the storyboard to match.

## The diagram is Mermaid

Edit the block in the README. Its arrows carry the numbers of the step list
under it; change both together. It has six nodes, one highlighted, and no
pinned colour block, so it follows the reader's theme. The lint warns that
the look is not pinned; that warning stands on purpose, because a pinned
light palette cannot adapt to GitHub's dark mode. Mermaid renders on
github.com only: other renderers show the source, and the numbered steps
under it say the same thing.

## Numbers stay text

The results are a table, the better value in bold, with source and date in
the caption under it. After a new measurement, change that table and the
count in the pitch together; the check fails until both agree with the
record. The case-by-case table and the notes under it are not checked: read
them against the new record by hand.

## Rules

- Text first: a flow line, a table or numbered steps before a diagram, a
  diagram before an image.
- The demo proves the first command and sits right after it. It is the one
  visual that moves.
- A source beside every asset. An image with no source fails the check.
- No hosted widgets, no hotlinked images.
- The storyboard feeds other surfaces: `cast-render` renders it as a video
  segment in the same theme.
