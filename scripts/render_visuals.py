#!/usr/bin/env python3
"""Regenerate or check the visuals from the sources that sit beside them.

One pipeline, one theme, for every visual this repository publishes: the README's demo GIF
(a storyboard that executes nothing), its overview picture and the social preview card (both
from one JSON spec). Numbers stay text in the README. The tools are authoring-time skills
(terminaltor, diagram-skills), not dependencies of this repository: `--check` runs without
them and is part of `make check`; rendering needs them.

    render_visuals.py --check     sources exist, the README shows them, the demo is cut from a
                                  real run, the published numbers equal the evidence records
    render_visuals.py             regenerate every visual (`make visuals`)
    render_visuals.py --self-test

The companion skills are looked for in $VISUAL_SKILLS_DIR (a list, os.pathsep-separated),
then in checkouts next to this repository, then where skills get installed.
Exit codes: 0 ok, 1 a check failed, 2 a tool or a file is missing.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The studio palette of the diagram skills, as a terminal theme: canvas, ink, then 16 colours.
STUDIO = (
    "EEEFF4,232F3E,232F3E,E8563F,2E7A3F,B7791F,2F5FA8,5B4AAE,2F5FA8,5B6472,"
    "5B6472,E8563F,2E7A3F,B7791F,2F5FA8,5B4AAE,2F5FA8,232F3E"
)
DEMO = {
    "storyboard": "assets/demo/demo.json",
    "cast": "assets/demo/demo.cast",
    "gif": "assets/demo/demo.gif",
    "truth": "assets/demo/real-output.txt",  # what the skill's checker really printed
    "session": "assets/demo/real-session.txt",  # that run's prompt (first line), then its reply
    "tools": "assets/demo/real-tools.txt",  # that run's tool calls, one per line: Name(args)
}
PICTURE = {  # one spec, two renders: the README's overview and the social preview card
    "spec": "assets/how-it-works.spec.json",
    "readme": "assets/how-it-works.png",
    "social": "assets/social-preview.png",
}
SKILL_ROOTS = ("../terminaltor/skills", "../diagram-skills/skills", ".claude/skills")
INSTALLED = ("~/.claude/skills", "~/.agents/skills")
IMAGE = re.compile(r"!\[[^\]]*\]\(([^)\s]+)|<img[^>]+src=[\"']([^\"']+)")


def skill_script(skill: str, script: str) -> Path | None:
    """The newest reachable copy of a companion skill's script, or None."""
    named = [p for p in os.environ.get("VISUAL_SKILLS_DIR", "").split(os.pathsep) if p]
    roots = [*named, *(ROOT / r for r in SKILL_ROOTS), *(Path(r).expanduser() for r in INSTALLED)]
    for root in roots:
        path = Path(root) / skill / "scripts" / script
        if path.is_file():
            return path
    return None


def run(*argv: object, quiet: bool = True) -> None:
    """Run a tool with an argv list; its failure is this script's exit 2."""
    done = subprocess.run(
        [str(a) for a in argv], cwd=ROOT, capture_output=quiet, text=True, check=False
    )
    if done.returncode:
        raise SystemExit(
            f"error: {argv[0]} failed\n{(done.stdout or '') + (done.stderr or '')}".rstrip()
        )


def quotes_truth(out: list, truth: list[str]) -> str | None:
    """None when a storyboard `out` block follows the real output; else what is wrong.

    A string must be the start of the real line at that position (shortened at most), and an
    integer must elide exactly that many real lines. The block may stop before the output ends.
    """
    plain = [re.sub(r"\*\*", "", item).strip() if isinstance(item, str) else item for item in out]
    first = next((item for item in plain if isinstance(item, str)), None)
    starts = [i for i, line in enumerate(truth) if first and line.strip().startswith(first)]
    if not starts:
        return f"`{first}` is not in the real output"
    at = starts[0]
    for item in plain:
        if isinstance(item, int):
            at += item
        elif at >= len(truth) or not truth[at].strip().startswith(item):
            real = truth[at].strip() if at < len(truth) else "the end of the output"
            return f"`{item}` is shown where the real output has `{real}`"
        else:
            at += 1
    return None


def words(text: str) -> list[str]:
    return re.findall(r"\w+(?:\.\w+)*", text.casefold())  # a path or a flag is several words


def shortened(short: str, real: str) -> bool:
    """True when `short` is `real` with words left out: none added, none moved."""
    rest = iter(words(real))
    return all(word in rest for word in words(short))


def said(reply: str, real: str) -> str | None:
    """The first phrase of a storyboard reply that the real reply does not contain, or None."""
    plain = re.sub(r"[*`#]", "", real).casefold()
    phrases = re.split(r"[.:]\s+|\.$", re.sub(r"[*`]", "", reply))
    return next((p for p in phrases if p and p.casefold() not in plain), None)


def published(pages: dict[str, str], records: dict[str, dict]) -> list[str]:
    """Where a results table or the pitch differs from the latest outcome records."""
    wrong, counts = [], set()
    for skill, record in records.items():
        total = record["arms"]["forced"]["started"]
        with_skill, without = (record["arms"][arm]["passed"] for arm in ("forced", "none"))
        counts |= {f"{with_skill} of {total}", f"{without} of {total}"}
        for name, text in pages.items():
            row = next((ln for ln in text.splitlines() if ln.startswith(f"| `{skill}` | ")), "")
            if f"{with_skill} of {total}" not in row or f"{without} of {total}" not in row:
                wrong.append(
                    f"{name}: the results row of {skill} should hold {with_skill} and {without}"
                    f" of {total}"
                )
    pitch = next(iter(pages.values()), "").split("\n## ")[0]  # above the first heading
    wrong += [
        f"README.md: `{count}` in the pitch is in no outcome record"
        for count in re.findall(r"\d+ of \d+", pitch)
        if count not in counts
    ]
    return wrong


def latest_lift(skill_dir: Path) -> dict | None:
    lines = (skill_dir / "evals" / "evidence.jsonl").read_text(encoding="utf-8").splitlines()
    lifts = [r for r in map(json.loads, filter(None, lines)) if r.get("kind") == "lift"]
    done = [r for r in lifts if r.get("verdict") != "INCONCLUSIVE"]
    return done[-1] if done else None


def check() -> list[str]:
    """Every problem found; nothing is written."""
    problems = []
    needed = [*DEMO.values(), *PICTURE.values()]
    problems += [f"{path}: missing" for path in needed if not (ROOT / path).is_file()]
    if problems:
        return problems
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    shown = {a or b for a, b in IMAGE.findall(re.sub(r"<!--.*?-->", "", readme, flags=re.S))}
    local = {s for s in shown if not s.startswith(("http://", "https://")) and "icon" not in s}
    made = {DEMO["gif"], PICTURE["readme"]}
    problems += [
        f"README.md: shows {s}, which has no source in this pipeline" for s in sorted(local - made)
    ]
    problems += [f"README.md: does not show {s}" for s in sorted(made - local)]
    truth = (ROOT / DEMO["truth"]).read_text(encoding="utf-8").splitlines()
    asked, _, reply = (ROOT / DEMO["session"]).read_text(encoding="utf-8").partition("\n")
    calls = [c.partition("(") for c in (ROOT / DEMO["tools"]).read_text("utf-8").splitlines()]
    board = json.loads((ROOT / DEMO["storyboard"]).read_text(encoding="utf-8"))
    for number, step in enumerate(board.get("steps", []), 1):
        where = f"{DEMO['storyboard']} step {number}"
        if step.get("out"):
            wrong = quotes_truth(step["out"], truth)
            problems += [f"{where}: {wrong}"] if wrong else []
        if "tool" in step:
            name, _, args = step["tool"].partition("(")
            if not any(name == real and shortened(args, rest) for real, _, rest in calls):
                problems.append(f"{where}: `{step['tool']}` is not a tool call of the real run")
        if "prompt" in step and not shortened(step["prompt"], asked):
            problems.append(f"{where}: the prompt adds or moves words of the real prompt")
        if "say" in step and (invented := said(step["say"], reply)):
            problems.append(f"{where}: `{invented}` is not in the real reply")
    block = re.search(r"```text\n(open for the owner.*?)```", readme, flags=re.S)
    for line in block.group(1).splitlines() if block else ():
        if not line.strip().startswith("...") and line.rstrip() not in [t.rstrip() for t in truth]:
            problems.append(
                f"README.md: quick-start output line `{line.strip()}` is not in the real output"
            )
    skills = sorted(p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md"))
    records = {s: r for s in skills if (r := latest_lift(ROOT / "skills" / s))}
    problems += published({"README.md": readme}, records)
    compiler = skill_script("cast-storyboard", "storyboard_cast.py")
    if compiler:  # the same storyboard always compiles to the same bytes
        with tempfile.TemporaryDirectory() as tmp:
            run(sys.executable, compiler, ROOT / DEMO["storyboard"], Path(tmp, "demo.cast"))
            if Path(tmp, "demo.cast").read_bytes() != (ROOT / DEMO["cast"]).read_bytes():
                problems.append(f"{DEMO['cast']}: stale, the storyboard compiles to something else")
    else:
        print(
            "note: cast-storyboard is not installed, so the cast was not recompiled for comparison"
        )
    return problems


def render() -> None:
    """Rebuild every visual from its source. Needs the companion skills and their binaries."""
    tools = {
        "cast-storyboard": skill_script("cast-storyboard", "storyboard_cast.py"),
        "illustration-draw": skill_script("illustration-draw", "arch_svg.py"),
        "svg lint": skill_script("diagram-review", "svg_lint.py"),
        **{b: shutil.which(b) for b in ("agg", "rsvg-convert")},
    }
    missing = [name for name, found in tools.items() if not found]
    if missing:
        raise SystemExit(
            f"error: missing {', '.join(missing)}. Install the skills (`npx skills add"
            " Paldom/terminaltor`, `npx skills add Paldom/diagram-skills`) and the binaries"
            " `agg` and `rsvg-convert`, or point VISUAL_SKILLS_DIR at the skills"
        )
    with tempfile.TemporaryDirectory() as tmp:
        run(
            sys.executable, tools["cast-storyboard"], ROOT / DEMO["storyboard"], ROOT / DEMO["cast"]
        )
        raw = Path(tmp, "demo.gif")
        run("agg", "--theme", STUDIO, "--font-size", 20, "--fps-cap", 24, "--idle-time-limit", 2,
            "--last-frame-duration", 3, ROOT / DEMO["cast"], raw)  # fmt: skip
        if shutil.which("gifsicle"):
            run("gifsicle", "-O3", "--lossy=80", "--colors", 128, raw, "-o", ROOT / DEMO["gif"])
        else:
            shutil.copyfile(raw, ROOT / DEMO["gif"])
        print(f"rendered {DEMO['gif']}")
        draw, spec = tools["illustration-draw"], ROOT / PICTURE["spec"]
        svg, card = Path(tmp, "picture.svg"), Path(tmp, "card.svg")
        run(sys.executable, draw, spec, "--out", svg)
        run(sys.executable, tools["svg lint"], svg, "--diagram")  # exits 1 on a lint error
        run("rsvg-convert", "-z", 2, svg, "-o", ROOT / PICTURE["readme"])  # twice the drawn size
        print(f"rendered {PICTURE['readme']}")
        run(sys.executable, draw, spec, "--canvas", "social", "--out", card)  # the same spec
        # The card travels without the README around it, so it carries the project's name.
        name = (
            '<text x="84" y="68" font-family="Manrope, Inter, Helvetica, Arial, sans-serif"'
            ' font-size="32" font-weight="700" fill="#232F3E">Design System Skills</text>\n</svg>'
        )
        body = card.read_text(encoding="utf-8").rstrip().removesuffix("</svg>")
        card.write_text(body + name, encoding="utf-8")
        run("rsvg-convert", "-w", 1280, card, "-o", ROOT / PICTURE["social"])
        print(f"rendered {PICTURE['social']}")


def self_test() -> None:
    truth = ["open (3):", "  a [x]", "  b [y] 1 | 2", "  c [z]", "0 error(s)", "size line"]
    assert quotes_truth(["open (3):", 1, "  **b [y] 1 | 2**", 1, "0 error(s)"], truth) is None
    assert (
        quotes_truth(["open (3):", "  a [x]", 2, "0 error"], truth) is None
    )  # shortened, stops early
    assert "is shown where" in quotes_truth(
        ["open (3):", 2, "  b [y] 1 | 2"], truth
    )  # wrong elision
    assert "not in the real output" in quotes_truth(["open (9):"], truth)  # an invented line
    real = "Turn the material in brand/ into a DESIGN.md, for our coding agents."
    assert shortened("turn brand/ into a **DESIGN.md** for our agents", real)
    assert not shortened("turn brand/ into a great DESIGN.md", real)  # a word added
    assert not shortened("turn a DESIGN.md into brand/", real)  # words moved
    assert shortened(
        "check_spec.py --design DESIGN.md)",
        "python3 -I a/b/check_spec.py --design DESIGN.md --ledger x.json)",
    )
    assert not shortened("check_spec.py --fix)", "python3 a/check_spec.py --design DESIGN.md)")
    reply = "## Needs your decision\n1. **The blue is a different shade.** I left `rounded` out."
    assert said("Needs your decision: the blue is a different shade.", reply) is None
    assert said("The blue is fixed. I left rounded out.", reply) == "The blue is fixed"
    records = {
        "demo-skill": {
            "arms": {"forced": {"passed": 5, "started": 5}, "none": {"passed": 2, "started": 5}}
        }
    }
    row = "| `demo-skill` | 2 of 5 | **5 of 5** | +60 points | 8 of 8 | 0 of 8 |"
    pages = {"README.md": f"It passed 5 of 5, not 2 of 5.\n## Results\n{row}"}
    assert published(pages, records) == []
    drifted = published({"README.md": pages["README.md"].replace("| 2 of 5", "| 3 of 5")}, records)
    assert len(drifted) == 1 and "results row" in drifted[0], drifted
    stale = published({"README.md": pages["README.md"].replace("5 of 5,", "4 of 5,")}, records)
    assert len(stale) == 1 and "pitch" in stale[0], stale
    print("self-test ok")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="verify, write nothing")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return 0
    if not args.check:
        render()
    problems = check()
    for problem in problems:
        print(problem)
    print(
        f"visuals: {len(problems)} problem(s)"
        if problems
        else "visuals: sources, demo lines and numbers agree"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as stop:
        if isinstance(stop.code, str):  # a missing tool or a failed one
            print(stop.code, file=sys.stderr)
            sys.exit(2)
        raise
