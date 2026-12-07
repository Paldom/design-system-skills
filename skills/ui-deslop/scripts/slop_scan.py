#!/usr/bin/env python3
"""Scan UI source for the measured tells of generic AI-generated design.

A static scan of HTML, JSX/TSX, Vue, Svelte, Astro and CSS. It reads the paths
it is given, writes nothing and uses no network.

It blocks only on patterns that published audits counted about four times as
often on AI-built pages as on hand-made ones. Weaker signals are reported as
`review`. Patterns that did not separate the two groups at all (purple, glass,
emoji, stock phrases) are not reported. Sources and rates: references/tells.md.

Levels:
    fail    a layout or labelling tell, or plain placeholder content. Fix it, or
            waive it with a traceable reason.
    verify  proof: quotes, ratings, counts, figures, prices. The scanner cannot
            tell real from invented. Find the source; never delete on a guess.
    review  weak on its own. A judgement call, never blocking.

Waive a code for one file with a comment in that file. The reason must name a
rule file that exists, or say that the owner supplied the content:
    deslop-ok: S05 pull quotes carry a left rule, see docs/brand.md "Quotes"
    deslop-ok: S13 prices confirmed by the owner
Every accepted waiver is listed in the output; one that cites nothing is rejected.

Usage:
    slop_scan.py PATH [PATH ...] [--json]
    slop_scan.py --self-test

Exit codes: 0 nothing to settle, 1 unwaived fail findings, 3 no fail left but
unsourced verify findings remain, 2 usage error.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import tempfile
from pathlib import Path

# ponytail: regex over masked source, not a renderer. It sees what is written,
# not what is painted; render and look before trusting a clean scan as "good".

EXTENSIONS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".css", ".scss"}
SKIP_DIRS = {"node_modules", "dist", "build", "out", ".next", ".nuxt", "coverage", "vendor"}
SKIP_NAME = re.compile(r"\.(min|test|spec|stories)\.|__(tests|mocks)__")
HUES = (
    "red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple"
    "|fuchsia|pink|rose"
)

VERIFY = (
    "Find its source. Supplied by the owner or the data: keep. Said to be invented, or written"
    " in this task without a source: take it out. Unknown: leave it and report it as unverified."
)
RULES = {
    "S01": (
        "eyebrow label",
        "Delete it, or say it in the heading. Repeated small caps labels are the strongest tell.",
    ),
    "S02": (
        "pill above the headline",
        "Delete it; real news belongs in the copy or the navigation.",
    ),
    "S03": (
        "icon in a tinted tile",
        "Drop the tile. Let the content decide the form: a list, a table, steps, a photo.",
    ),
    "S04": ("coloured glow", "Remove the coloured shadow."),
    "S05": ("accent stripe on a card", "Remove the thick coloured edge."),
    "S06": ("standalone figures", VERIFY),
    "S07": ("attributed quote", VERIFY),
    "S08": ("rating", VERIFY),
    "S09": ("count or track-record claim", VERIFY),
    "S10": ("placeholder content", "Replace with the real value or the prop that carries it."),
    "S11": (
        "gradient text",
        "Weak on its own (about 2x). Remove unless the brief or brand calls for it.",
    ),
    "S12": (
        "italic word in the headline",
        "Mixed evidence. Remove unless it is a deliberate brand device.",
    ),
    "S13": ("standalone money amount", VERIFY),
    "S14": (
        "stock icon set",
        "A toolchain marker, not a flaw. Changing it is a brand decision: mention it, do not act.",
    ),
    "W00": (
        "waiver without a traceable reason",
        "Name the rule file that requires the pattern, or say the owner supplied the content.",
    ),
}
LEVEL = {
    "S02": "fail", "S04": "fail", "S05": "fail", "S06": "verify", "S07": "verify",
    "S08": "verify", "S09": "verify", "S10": "fail", "S11": "review", "S12": "review",
    "S13": "verify", "S14": "review", "W00": "fail",
}  # fmt: skip

TAG = re.compile(
    r"<([A-Za-z][\w.:-]*)((?:[^<>\"'{}]|\"[^\"]*\"|'[^']*'|\{(?:[^{}]|\{[^{}]*\})*\})*)>"
)
CLASS_ATTR = re.compile(
    r"\b(?:class|className)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\{((?:[^{}]|\{[^{}]*\})*)\})"
)
STRING = re.compile(r"\"([^\"]*)\"|'([^']*)'|`([^`]*)`")
CSS_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
WAIVER = re.compile(r"deslop-ok:\s*((?:[SW]\d\d[,\s]*)+)([^\n*]*?)(?:\*/|-->|\n|$)")
ICON = re.compile(
    r"<svg\b|<i\b|<[A-Z][\w.]*\b|&#\d{4,6};|&#x[0-9a-fA-F]{4,5};|[\u2190-\u2bff\U0001f000-\U0001faff]"
)
FIGURE = re.compile(r"[+\-\u2212]?[$€£]?\d[\d.,]*\s?(?:[kKmMbB]|bn|\+|%|x|\u00d7|/\s?\d+)*\+?")
QUOTE_BY = re.compile(
    r"\b(?:CEO|CTO|CFO|COO|CMO|Founder|Co-?founder|VP|Head of \w+|Director|Owner|Manager"
    r"|Product Lead|Engineer|Designer)\s*(?:,|\bat\b|@|·|\|)\s*[A-Z]"
)
CLAIM = re.compile(
    r"\b\d[\d.,]*\s?[kKmM]?\+\s*(?:happy |satisfied |active |paying |loyal )?(?:users|customers"
    r"|clients|teams|companies|developers|businesses|downloads|reviews|projects|homes)\b"
    r"|\bTrusted by\b|\b\d{2,3}(?:\.\d+)?%\s+(?:uptime|satisfaction|faster|success)"
    r"|\b\d+\+?\s+years?\s+of\s+(?:experience|excellence|service)",
    re.I,
)
RATING = re.compile(r"[★⭐]{3,}|(?:<Star\b[^>]*/?>\s*){4,}|\b[45]\.\d\s?/\s?5\b")
PLACEHOLDER = re.compile(
    # a literal name after the greeting; `{userName}` or a closing tag ends the match
    r"Welcome back,(?:\s|\{\s*[\"'][^\"'{}]*[\"']\s*\}|<(?:span|strong|em|b)\b[^>]*>)*[A-Z][a-z]+\b"
    r"|\b(?:John|Jane) (?:Doe|Smith)\b"
    r"|\bAcme (?:Inc|Corp|Co)\b|\bLorem ipsum\b|\(555\)\s?\d{3}|\b(?:you|user|name)@example\.com\b"
)


def mask(text: str, markup: bool) -> str:
    """Blank out comments and embedded code samples, keeping every offset."""

    def blank(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    text = re.sub(r"<!--[\s\S]*?-->", blank, text)
    text = re.sub(r"/\*[\s\S]*?\*/", blank, text)
    text = re.sub(r"(?m)(?<![:\"'\w/])//[^\n]*", blank, text)
    for tag in ("pre", "code", "svg") + (("script",) if markup else ()):
        text = re.sub(rf"<{tag}\b[^>]*>[\s\S]*?</{tag}>", blank, text)
    return text


def class_tokens(attrs: str) -> list[str]:
    m = CLASS_ATTR.search(attrs)
    if not m:
        return []
    if m.group(3) is not None:  # className={cn("a", cond && "b")}
        value = " ".join("".join(s) for s in STRING.findall(m.group(3)))
    else:
        value = m.group(1) or m.group(2) or ""
    return value.split()


def base(token: str) -> str:
    """`md:hover:shadow-blue-500/40` -> `shadow-blue-500/40`."""
    return token.rsplit(":", 1)[-1] if "[" not in token else token


def chromatic(color: str) -> bool:
    """True for a colour that is clearly not a grey. Unresolvable values are not."""
    m = re.fullmatch(r"#([0-9a-fA-F]{3,8})", color.strip())
    if m:
        h = m.group(1)
        h = "".join(c * 2 for c in h[:3]) if len(h) in (3, 4) else h[:6]
        rgb = [int(h[i : i + 2], 16) for i in (0, 2, 4)]
    else:
        nums = re.findall(r"\d+(?:\.\d+)?", color)
        if not color.strip().startswith("rgb") or len(nums) < 3:
            return False
        rgb = [float(n) for n in nums[:3]]
    return max(rgb) - min(rgb) >= 40


def glowing(shadow: str) -> bool:
    """True when a box-shadow value has a layer with a wide blur in a non-grey colour."""
    for layer in re.split(r",(?![^()]*\))", shadow):
        colors = re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", layer)
        # offsets may be a bare 0, so read lengths only after the colours are gone
        rest = re.sub(r"#[0-9a-fA-F]{3,8}\b|\w+\([^)]*\)", " ", layer)
        lengths = re.findall(r"(-?\d*\.?\d+)(px|rem|em)?", rest)
        blur = (
            float(lengths[2][0]) * (1 if lengths[2][1] in ("px", "") else 16)
            if len(lengths) > 2
            else 0
        )
        if blur >= 16 and any(chromatic(c) for c in colors):
            return True
    return False


def scan_text(text: str, suffix: str) -> tuple[list[dict], list[dict]]:
    """Findings and waivers for one file's text."""
    waivers = []
    for m in WAIVER.finditer(text):
        codes = re.findall(r"[SW]\d\d", m.group(1))
        reason = m.group(2).strip(" -:")
        waivers.append(
            {"codes": codes, "reason": reason, "line": text.count("\n", 0, m.start()) + 1}
        )
    markup = suffix not in (".css", ".scss")
    src = mask(text, markup and suffix in (".html", ".htm"))
    found: list[dict] = []

    def add(code: str, pos: int, what: str, level: str | None = None) -> None:
        found.append(
            {
                "code": code,
                "level": level or LEVEL[code],
                "line": src.count("\n", 0, pos) + 1,
                "what": " ".join(what.split())[:60],
            }
        )

    eyebrows, tiles, used = [], [], []
    h1 = re.search(r"<h1\b", src)
    for m in TAG.finditer(src) if markup else ():
        tag, tokens = m.group(1), class_tokens(m.group(2))
        if not tokens:
            continue
        used += tokens
        bases = [base(t) for t in tokens]
        joined = " ".join(bases)
        if (
            tag != "th"
            and "uppercase" in bases
            and re.search(r"\btracking-(?:wide|wider|widest|\[)", joined)
        ):
            eyebrows.append((m.start(), "uppercase " + next(b for b in bases if "tracking-" in b)))
        if (
            h1
            and h1.start() - 800 < m.start() < h1.start()
            and tag not in ("button", "input", "img", "nav", "header")
            and "rounded-full" in bases
            and re.search(r"\bpx-\d", joined)
            and re.search(r"\btext-(?:xs|sm)\b", joined)
        ):
            add("S02", m.start(), "rounded-full " + tag)
        sized = re.search(r"\bsize-(?:8|9|1\d)\b", joined) or (
            re.search(r"\bh-(?:8|9|1\d)\b", joined) and re.search(r"\bw-(?:8|9|1\d)\b", joined)
        )
        tinted = re.search(r"\bbg-[a-z-]+-(?:50|100|200)\b|\bbg-[\w-]+/(?:5|10|15|20)\b", joined)
        if sized and tinted and re.search(r"\brounded-(?:md|lg|xl|2xl|3xl|full)\b", joined):
            inner = src[m.end() : m.end() + 240]
            if ICON.search(inner.split("</", 1)[0] + inner[:80]):
                tiles.append((m.start(), tinted.group(0)))
        glow = [b for b in bases if re.fullmatch(rf"shadow-(?:{HUES})-\d{{2,3}}(?:/\d+)?", b)]
        glow += [
            b for b in tokens if b.startswith("shadow-[") and glowing(b[8:-1].replace("_", " "))
        ]
        if glow:
            add("S04", m.start(), glow[0])
        if (
            tag != "blockquote"  # a left rule on a quotation is typographic convention
            and re.search(r"\bborder-[lt]-(?:4|8|\[[3-9]px\])", joined)
            and re.search(rf"\bborder-(?:[lt]-)?(?:{HUES})-\d{{2,3}}\b", joined)
            and re.search(r"\b(?:rounded|shadow|bg-|p-\d)", joined)
        ):
            add("S05", m.start(), next(b for b in bases if re.match(r"border-[lt]-", b)))
        if "bg-clip-text" in bases and "text-transparent" in bases:
            add("S11", m.start(), "bg-clip-text text-transparent")

    usage = " " + " ".join(used) + " "
    for m in CSS_BLOCK.finditer(src):
        selector, decls = m.group(1), m.group(2)
        pos = m.start(2)
        spacing = re.search(r"letter-spacing\s*:\s*([^;}]+)", decls)
        if (
            re.search(r"text-transform\s*:\s*uppercase", decls)
            and spacing
            and not re.match(r"(?:0[a-z%]*|normal)\s*$", spacing.group(1).strip())
            and not re.search(r"\bth\b|thead", selector)
        ):
            names = re.findall(r"\.([\w-]+)", selector)
            uses = sum(usage.count(f" {n} ") for n in names)
            for _ in range(2 if (not names or uses >= 2 or not markup) else 1):
                eyebrows.append(
                    (pos, "text-transform:uppercase letter-spacing " + selector.strip())
                )
        shadow = re.search(r"box-shadow\s*:\s*([^;}]+)", decls)
        if shadow and glowing(shadow.group(1)):
            add("S04", pos, "box-shadow " + selector.strip())
        edge = re.search(
            r"border-(?:left|top)\s*:\s*(\d+)px\s+solid\s+(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\))", decls
        )
        if (
            edge
            and int(edge.group(1)) >= 3
            and chromatic(edge.group(2))
            and re.search(r"border-radius|box-shadow|background|padding", decls)
        ):
            add("S05", pos, "border edge " + selector.strip())
        if re.search(r"background-clip\s*:\s*text", decls):
            add("S11", pos, "background-clip:text " + selector.strip())

    icons = re.search(
        r"[\"']lucide-(?:react|vue|svelte|vue-next)[\"']|@lucide/|class=[\"']lucide\b", src
    )
    if icons:
        add("S14", icons.start(), "lucide")
    for pos, what in eyebrows:
        add("S01", pos, what, "fail" if len(eyebrows) >= 2 else "review")
    for pos, what in tiles:
        add("S03", pos, what, "fail" if len(tiles) >= 2 else "review")

    if markup:
        figures = []
        for m in re.finditer(r">\s*([^<>{}\n]{1,24}?)\s*<", src):
            node = html.unescape(m.group(1)).strip()
            plain = re.fullmatch(r"\d{1,4}", node)  # step numbers, years, small counts
            if node and not plain and FIGURE.fullmatch(node):
                figures.append((m.start(1), node))
        for pos, node in figures if len(figures) >= 3 else ():
            add("S13" if re.search(r"[$€£¥]", node) else "S06", pos, node)
        for m in re.finditer(
            r"<blockquote\b|\b(?:class|className|id)=[\"'][^\"']*testimonial", src
        ):
            add("S07", m.start(), "quote block")
        for code, pattern in (
            ("S07", QUOTE_BY),
            ("S08", RATING),
            ("S09", CLAIM),
            ("S10", PLACEHOLDER),
        ):
            for m in pattern.finditer(src):
                add(code, m.start(), re.sub(r"<[^>]+>|\{[^{}]*\}", " ", m.group(0)))
        for m in re.finditer(r"<h1\b[^>]*>([\s\S]{0,400}?)</h1>", src):
            if re.search(
                r"<(?:em|i)\b|\bitalic\b[^\"'>]*\bfont-serif\b|\bfont-serif\b[^\"'>]*\bitalic\b",
                m.group(1),
            ):
                add("S12", m.start(), "italic word in h1")

    seen, unique = set(), []
    for f in sorted(found, key=lambda f: (f["line"], f["code"])):
        if (f["code"], f["line"]) not in seen:
            seen.add((f["code"], f["line"]))
            unique.append(f)
    return unique, waivers


def traceable(reason: str, origin: Path) -> bool:
    """A waiver names a rule file that exists, or says the owner supplied the content."""
    if len(reason.split()) < 3:
        return False
    if re.search(r"\b(?:owner|user|client|customer)\b", reason, re.I):
        return True
    folders = [origin.parent, *origin.parent.parents][:8]
    cited = re.findall(r"[\w./-]+\.(?:md|mdx|pdf|txt|json|ya?ml|css)\b", reason)
    return any((folder / path).is_file() for path in cited for folder in folders)


def scan(paths: list[Path]) -> dict:
    files = []
    for p in paths:
        if p.is_dir():
            files += [
                f
                for f in sorted(p.rglob("*"))
                if f.is_file()
                and f.suffix.lower() in EXTENSIONS
                and not SKIP_DIRS.intersection(f.parts)
                and not SKIP_NAME.search(f.name + "/".join(f.parts))
            ]
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(p)
    findings, waived = [], []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        found, waivers = scan_text(text, f.suffix.lower())
        ok = {}
        for w in waivers:
            if traceable(w["reason"], f.resolve()):
                ok.update(dict.fromkeys(w["codes"], w["reason"]))
            else:
                found.append(
                    {
                        "code": "W00",
                        "level": "fail",
                        "line": w["line"],
                        "what": ",".join(w["codes"]),
                    }
                )
        for item in found:
            item["file"] = str(f)
            item["rule"] = RULES[item["code"]][0]
            if item["code"] in ok:
                waived.append(dict(item, reason=ok[item["code"]]))
            else:
                findings.append(item)
    counts = {
        lvl: sum(1 for f in findings if f["level"] == lvl) for lvl in ("fail", "verify", "review")
    }
    return {
        "findings": findings,
        "waived": waived,
        "summary": dict(counts, waived=len(waived), files=len(files)),
    }


def render(report: dict) -> str:
    lines = [
        f"{f['file']}:{f['line']}  {f['code']} {f['level']:<6} {f['rule']}  [{f['what']}]"
        for f in report["findings"]
    ]
    lines += [
        f"waived {w['file']}:{w['line']}  {w['code']} {w['rule']} - {w['reason']}"
        for w in report["waived"]
    ]
    for code in sorted({f["code"] for f in report["findings"]}):
        lines.append(f"  {code} {RULES[code][0]}: {RULES[code][1]}")
    s = report["summary"]
    lines.append(
        f"{s['fail']} fail, {s['verify']} verify, {s['review']} review, {s['waived']} waived"
        f" in {s['files']} file(s)"
    )
    if s["fail"]:
        lines.append("exit 1: fix the fail findings, or waive one that a written rule requires")
    elif s["verify"]:
        lines.append(
            "exit 3: nothing blocks; each verify finding still needs a source or the owner"
        )
    return "\n".join(lines)


def self_test() -> None:
    slop = """<body>
<span class="rounded-full bg-indigo-50 px-3 py-1 text-xs">New</span>
<h1>Ship <span class="bg-clip-text text-transparent">faster</span></h1>
<a class="shadow-lg shadow-indigo-500/40">Go</a>
<p class="text-xs uppercase tracking-widest">Features</p><h2>What</h2>
<p class="text-xs uppercase tracking-widest">Proof</p><h2>Why</h2>
<div class="h-10 w-10 rounded-lg bg-indigo-50">&#128295;</div>
<div class="h-10 w-10 rounded-lg bg-indigo-50"><svg></svg></div>
<div class="rounded-xl border-l-4 border-indigo-500 p-6">Fast</div>
<blockquote class="border-l-4 border-indigo-500 p-6">Great. Ann Lee, CEO at Foo</blockquote>
<p class="text-4xl">10,000+</p><p class="text-4xl">99%</p><p class="text-4xl">24/7</p>
<p>Trusted by 500+ teams</p><p>Welcome back, John</p>
</body>"""
    codes = {f["code"] for f in scan_text(slop, ".html")[0]}
    assert codes >= {"S01", "S02", "S03", "S04", "S05", "S06", "S07", "S09", "S10", "S11"}, codes
    glow = '<a class="shadow-[0_0_40px_rgba(124,58,237,0.5)]">x</a><b class="shadow-[0_1px_2px_#0001]">y</b>'
    assert [f["code"] for f in scan_text(glow, ".html")[0]] == ["S04"]
    bound = "<h1>Welcome back, {userName}</h1>\n<section><h2>Your numbers</h2></section>"
    assert scan_text(bound, ".tsx")[0] == []  # a bound name is not a placeholder
    literal = '<h1>Welcome back,{" "}<span className="x">Dana</span></h1>'
    assert [f["code"] for f in scan_text(literal, ".tsx")[0]] == ["S10"]
    icons = 'import { Menu } from "lucide-react";\nexport const A = () => <Menu />;\n'
    assert [(f["code"], f["level"]) for f in scan_text(icons, ".tsx")[0]] == [("S14", "review")]
    clean = """<body><h1>Bike repair in Bristol</h1><!-- <p class="uppercase tracking-wide">x</p> -->
<table><th class="text-xs uppercase tracking-wider">Service</th></table>
<p>Full service, two working days. &pound;85.</p><p class="uppercase tracking-wide">Open today</p>
<div class="h-10 w-10 rounded-full bg-slate-100">AB</div><pre><blockquote>x</blockquote></pre>
<span>1</span><span>2</span><span>3</span><p>Copyright 2026</p></body>"""
    found = scan_text(clean, ".html")[0]
    assert [f["level"] for f in found] == ["review"], found  # one lone label is not a pattern
    css = ".eyebrow{text-transform:uppercase;letter-spacing:.12em}.c{box-shadow:0 8px 30px rgba(99,102,241,.4)}"
    assert {f["code"] for f in scan_text(css, ".css")[0]} == {"S01", "S04"}
    grey = ".c{box-shadow:0 8px 30px rgba(0,0,0,.2);border-left:1px solid #6366f1}"
    assert scan_text(grey, ".css")[0] == []
    jsx = 'const A = () => <p className={cn("uppercase", on && "tracking-wider")}>A</p>;\n' * 2
    assert [f["code"] for f in scan_text(jsx, ".tsx")[0]] == ["S01", "S01"]
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        (Path(tmp) / "brand.md").write_text("## Labels\n")
        page.write_text(
            slop + "\n<!-- deslop-ok: S01 section labels are house style, brand.md Labels -->"
        )
        report = scan([Path(tmp)])
        assert all(f["code"] != "S01" for f in report["findings"]) and len(report["waived"]) == 2
        for untraceable in ("S01", "S01 it looks fine to me", "S01 see nowhere.md for the rule"):
            page.write_text(slop + f"\n<!-- deslop-ok: {untraceable} -->")
            assert {"W00", "S01"} <= {f["code"] for f in scan([page])["findings"]}, untraceable
        proof = "<body><blockquote>Lovely. Bea, a regular</blockquote><p>Open daily</p></body>"
        page.write_text(proof)
        assert scan([page])["summary"] == {
            "fail": 0,
            "verify": 1,
            "review": 0,
            "waived": 0,
            "files": 1,
        }
        page.write_text(proof + "<!-- deslop-ok: S07 quote supplied by the owner -->")
        assert scan([page])["summary"]["verify"] == 0
        (Path(tmp) / "ok.html").write_text(clean)
        assert scan([Path(tmp) / "ok.html"])["summary"]["fail"] == 0
    print("self-test ok")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path, help="files or directories to scan")
    ap.add_argument("--json", action="store_true", help="machine-readable report")
    ap.add_argument("--self-test", action="store_true", help="run the built-in checks and exit")
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return 0
    if not args.paths:
        ap.print_usage(sys.stderr)
        return 2
    try:
        report = scan(args.paths)
    except FileNotFoundError as exc:
        print(f"error: no such file or directory: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 1 if report["summary"]["fail"] else 3 if report["summary"]["verify"] else 0


if __name__ == "__main__":
    sys.exit(main())
