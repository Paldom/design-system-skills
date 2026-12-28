# How the visuals are made

One pipeline makes every visual this repository publishes except the icon:
the README's overview picture, its terminal demo and the social preview card. Each has a
source file beside it, and all share one theme. Numbers stay text in the
README. Nothing here is a dependency of the skills: the tools are
authoring-time skills, and the files in `assets/` are what ships.

```bash
make visuals         # regenerate all of them from their sources
make visuals-check   # verify them; part of `make check`, needs no extra tool
```

| Visual | Used in | File | Source | Made with |
| --- | --- | --- | --- | --- |
| Overview picture | README, under the badges | `assets/how-it-works.png` | `assets/how-it-works.spec.json` | `illustration-draw`, architecture compiler, reviewed with `diagram-review` ([diagram-skills](https://github.com/Paldom/diagram-skills)) |
| Social preview card | for GitHub's social preview (an owner uploads it under Settings) and launch posts | `assets/social-preview.png` | the same spec, on the social canvas, with the project's name added | the same compiler |
| Terminal demo (the one that moves) | README, after the first command | `assets/demo/demo.gif` | `assets/demo/demo.json`, compiled to `demo.cast`; cut from the three `real-*.txt` files beside it | `cast-storyboard`, then `agg` as `cast-render` prescribes ([terminaltor](https://github.com/Paldom/terminaltor)) |
| Icon | README, first block | `assets/icon.svg` | the icon pipeline named in [readme-standard.md](readme-standard.md) | [icon-designer-skills](https://github.com/Paldom/icon-designer-skills) |

The README follows `readme-author` from
[github-skills](https://github.com/Paldom/github-skills) and this repository's
own [readme-standard.md](readme-standard.md). That skill takes text first and
keeps a compiled illustration for the case where one is asked for. This
README has one, the overview picture; everything else is tables and steps.

## One pipeline

`scripts/render_visuals.py` is the only place that knows which file is made
from which source and in which theme. It replaced the earlier demo tape, so
there is no second way to make a README or marketing image here: a new visual
gets a source in `assets/` and an entry in that script. `make visuals`
compiles the storyboard and renders the GIF, compiles the spec, lints it, and
exports the picture at twice the drawn size and the card at 1280 px. It needs
the two skill sets and the binaries `agg` and `rsvg-convert` (`gifsicle` if
present); it looks for the skills in `$VISUAL_SKILLS_DIR`, in checkouts next
to this repository, in this repository's own `.claude/skills/`, then where
skills are installed, and names what is missing.

`make visuals-check` writes nothing and needs none of them. It fails when:

- a source or a render is missing, the README shows an image this pipeline
  has no source for, or it does not show the picture or the demo;
- a line of the demo's output is not in the real output it claims to quote, or
  an elision hides a different number of lines than it says;
- the demo's prompt or a tool call adds or moves a word of the real one, or
  its reply holds a phrase the real reply does not;
- a line of the README's quick-start output block is not in that real output;
- the two pass counts in a results row of the README, or a count in its
  pitch, differ from the latest outcome record in a skill's
  `evals/evidence.jsonl` (the difference, the interval and the loading
  columns are not checked);
- the committed cast is not what the storyboard compiles to (checked when
  `cast-storyboard` is installed).

## One theme

Every generated visual uses `studio`, the built-in look of the diagram
skills: a cool grey canvas (`#EEEFF4`), ink text (`#232F3E`), one highlight.
The terminal demo is rendered in the same palette, with the amber `#B7791F`
as its highlight, because the pale yellow of the picture cannot be read as text.
The terminal's palette is one constant in the script; the picture's comes from
the compiler.

## The demo is mocked

`assets/demo/demo.json` is a storyboard. Compiling it executes nothing: no
agent runs, no quota is spent, and the result is the same bytes every time.
Mocked is not invented. Every line of the session is cut from one real run of
`design-md-setup`, on the brand-material fixture of the skill's first eval
case; only the window around it is drawn (the header, the mock folder name,
the spinner, the input box):

- the output block from `assets/demo/real-output.txt`, what the skill's checker
  printed, with elisions that count the hidden lines (the README's own output
  block quotes the same file: it shows three of the 14 entries and counts
  the other 11 in one hand-written line);
- the two tool calls from `assets/demo/real-tools.txt`, the run's skill load
  and its checker command, shown with words left out;
- the prompt and the reply from `assets/demo/real-session.txt`, which holds the
  real prompt on its first line and the agent's full answer below it. The
  prompt is the real one with words left out, and it keeps the request for the
  open decisions, because the reply shown answers it; the reply is a heading
  and a sentence of the answer.

The check above holds the storyboard to all three files. When the skill's
output changes, run it again, replace the files, and change the storyboard to
match.

## The picture is compiled

Edit the spec, never the image. `how-it-works.spec.json` is an architecture
spec: seven cards with no small print and no panel, numbered steps. The three
legend lines in the left column have the same length on purpose: the
compiler packs the legend row by row, and equal lengths keep its second
column straight. Its numbers are the numbers of the
step list under "How it works" in the README; change both together. The
takeaway is its `title`, which the compiler writes into the SVG and does not
draw; the README's alt text is shorter and written by hand. The social card
is the same spec fitted to the social canvas, so it never shows a different
flow.

## Numbers stay text

The results are a table, the better value in bold, with source and date in
the caption under it. After a new measurement, change that table and the
count in the pitch together; the check fails until both agree with the
record. The notes under the table are not checked: read them against the new
record by hand.

## Rules

- Text first. Tables, steps and plain numbers before an image; a compiled
  illustration only where one was asked for.
- The demo shows the first skill run and follows the quick-start commands. It
  is the one visual that moves.
- A source beside every asset. An image with no source fails the check.
- No hosted widgets, no hotlinked images.
- One pipeline. README visuals and marketing visuals come from the same
  sources through `make visuals`; the storyboard also renders as a video
  segment with `cast-render`, in the same theme.
