#!/usr/bin/env python3
"""Scan UI source for the measured tells of generic AI-generated design.

A static scan of HTML, JSX/TSX, Vue, Svelte, Astro and CSS. It reads the paths
it is given, writes nothing and uses no network.

It covers the part of the skill that source code can show. The rest has to be
looked at on the rendered page (SKILL.md, "What to look for"). Decoration that is
not a fault (glow, gradient text, an italic word) is not reported. Sources, rates
and the maintainer's ratings: references/tells.md and references/by-eye.md.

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
from collections.abc import Iterator
from pathlib import Path

# ponytail: regex over masked source, not a renderer. It sees what is written,
# not what is painted; render and look before trusting a clean scan as "good".

EXTENSIONS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".css", ".scss"}
SKIP_DIRS = {"node_modules", "dist", "build", "out", ".next", ".nuxt", "coverage", "vendor"}
SKIP_NAME = re.compile(r"\.(min|test|spec|stories)\.|__(tests|mocks)__|[tT]est-?[uU]tils")
GREY_NAME = re.compile(
    r"gr[ae]y|slate|zinc|neutral|stone|black|white|silver|border|line(?!ar)|muted|input|divider"
    r"|subtle|current",
    re.I,
)
# places where one marked side is a convention, not a card with a stripe
MARKED_SIDE = re.compile(
    r"\b(?:nav|a|hr|toc)\b|\btabs?(?![a-z])|menu|sidebar|timeline|diff|progress"
    r"|\b(?:active|current|selected)\b"
    r"|(?:^|[\s,>])(?:html|body|header|footer|table|thead|tr|th)(?![\w-])",
    re.I,
)
# tags whose edge is a page band, a table line or a pressed look
NO_BOX = {"html", "body", "header", "footer", "table", "thead", "tr", "th", "button"}
RADIUS = re.compile(r"border-radius\s*:(?!\s*0(?:px|rem|em|%)?\s*(?:;|$))")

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
        "Keep it only if it tells news with a date, a number or a place. Empty praise goes.",
    ),
    "S03": (
        "icon in a tinted tile",
        "Give all tiles one quiet tint that belongs to the page. One shared tint is fine.",
    ),
    "S05": (
        "one thicker side on a box",
        "Make the border even or drop it, and say the state in words. No strip or inset shadow"
        " instead. `review` = plain grey on a square box: may stay as an exception.",
    ),
    "S06": ("standalone figures", VERIFY),
    "S07": ("attributed quote", VERIFY),
    "S08": ("rating", VERIFY),
    "S09": ("count or track-record claim", VERIFY),
    "S10": ("placeholder content", "Replace with the real value or the prop that carries it."),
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
    "S02": "review", "S05": "fail", "S06": "verify", "S07": "verify", "S08": "verify",
    "S09": "verify", "S10": "fail", "S13": "verify", "S14": "review", "W00": "fail",
}  # fmt: skip

TAG = re.compile(
    r"<([A-Za-z][\w.:-]*)((?:[^<>\"'{}]|\"[^\"]*\"|'[^']*'|\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\})*)>"
)
CLASS_ATTR = re.compile(
    r"\b(?:class|className)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\})"
)
STRING = re.compile(r"\"([^\"]*)\"|'([^']*)'|`([^`]*)`")
WAIVER = re.compile(r"deslop-ok:\s*((?:[SW]\d\d[,\s]*)+)([^\n*]*?)(?:\*/|-->|\n|$)")
ICON = re.compile(
    r"<svg\b|<i\b|<(?!Image\b|Avatar)[A-Z][\w.]*\b|&#\d{4,6};|&#x[0-9a-fA-F]{4,5};|[\u2190-\u2bff\U0001f000-\U0001faff]"
)
FIGURE = re.compile(
    r"[+\-\u2212]?(?:[$€£¥]\s?)?\d[\d.,]*\s?(?:[kKmMbB]|bn|\+|%|x|\u00d7|/\s?\d+)*\+?"
    r"(?:\s?/\s?(?:mo|month|yr|year|week|user|seat))?"
)
# the same figures as data: `{ label: "Users", value: "10,000+" }`
DATA = re.compile(
    r"\b(?:value|number|stat|metric|count|price|amount)\s*:\s*[\"']([^\"'\n]{1,24})[\"']"
)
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
RATING = re.compile(
    r"[★⭐]{3,}|(?:<Star\b[^>]*/?>\s*){4,}|\b[1-5]\.\d\s?/\s?5\b"
    r"|(?:Array\(5\)|\[\s*[01],\s*[12],\s*[23],\s*[34],\s*[45]\s*\])[^<]{0,80}<Star\b"
)
PLACEHOLDER = re.compile(
    # a literal name after the greeting; `{userName}` or a closing tag ends the match
    r"Welcome back,(?:\s|\{\s*[\"'][^\"'{}]*[\"']\s*\}|<(?:span|strong|em|b)\b[^>]*>)*[A-Z][a-z]+\b"
    r"|\b(?:John|Jane) (?:Doe|Smith)\b"
    r"|\bAcme (?:Inc|Corp|Co)\b|\bLorem ipsum\b|\(555\)\s?\d{3}|\b[\w.+-]+@example\.com\b"
)


def mask(text: str, markup: bool) -> str:
    """Blank out comments and embedded code samples, keeping every offset."""

    def blank(m: re.Match) -> str:
        # an inline icon stays visible as one, whatever is drawn in it
        keep = "<svg" if m.group(0).startswith("<svg") else ""
        return keep + re.sub(r"[^\n]", " ", m.group(0)[len(keep) :])

    text = re.sub(r"<!--[\s\S]*?-->", blank, text)
    text = re.sub(r"/\*[\s\S]*?\*/", blank, text)
    text = re.sub(r"(?m)(?<![:\"'\w/])//[^\n]*", blank, text)
    for tag in ("pre", "code", "svg") + (("script",) if markup else ()):
        text = re.sub(rf"<{tag}\b[^>]*>[\s\S]*?</{tag}>", blank, text)
    return text


def class_tokens(attrs: str) -> list[str]:
    out: list[str] = []
    for m in CLASS_ATTR.finditer(attrs):
        value = m.group(1) or m.group(2) or m.group(3) or ""
        # className={cn("a", cond && "b")} and Vue's :class="['a', { 'b': on }]"
        if m.group(3) is not None or attrs[: m.start()].endswith(":"):
            value = " ".join("".join(s) for s in STRING.findall(value))
        out += [t.strip("\"'`${},") for t in value.split()]
    return [t for t in out if t]


def base(token: str) -> str:
    """`md:hover:bg-[#fff]` -> `bg-[#fff]`."""
    return re.sub(r"^(?:(?:[\w@/*.-]|\[[^\]]*\])+:)+", "", token).lstrip("!")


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


def coloured(value: str) -> bool:
    """False for a grey. A name this file cannot resolve is judged by what it says."""
    value = value.strip().lower()
    if re.match(r"#|rgb", value):
        return chromatic(value)
    numbers = [float(n) for n in re.findall(r"\d*\.?\d+", value)]
    if len(numbers) >= 3 and re.match(r"hsl|oklch", value):
        return numbers[1] >= (10 if value.startswith("hsl") else 0.03)
    return not GREY_NAME.search(value)


def thicker(widths: dict[str, float]) -> str | None:
    """The one side that is 3px or more and thicker than every other side."""
    side = max(widths, key=lambda k: widths[k])
    rest = [w for k, w in widths.items() if k != side]
    return side if widths[side] >= 3 and widths[side] > max(rest) else None


def css_edge(decls: str) -> tuple[str, bool] | None:
    """(what, coloured) when one side of a box is thicker than the others."""
    names = ("top", "right", "bottom", "left")
    widths, hues = dict.fromkeys(names, 0.0), dict.fromkeys(names, "currentcolor")
    logical = {"inline-start": "left", "inline-end": "right", "block-start": "top"}
    logical["block-end"] = "bottom"
    for prop, value in re.findall(r"(?<![\w-])border((?:-[a-z]+)*)\s*:\s*([^;]+)", decls):
        prop = prop.strip("-")
        kind = "color" if prop.endswith("color") else "width" if prop.endswith("width") else ""
        side = re.sub(r"-?(?:color|width)$", "", prop)
        side = logical.get(side, side)
        if side and side not in names:
            continue  # radius, style, image, collapse
        sides = (side,) if side else names
        flat = re.sub(r"\([^()]*\)", lambda m: "~" * len(m.group(0)), value)
        found = [
            float(n) * (16 if unit in ("rem", "em") else 1)
            for n, unit in re.findall(r"(?<![\w.#-])(\d*\.?\d+)(px|rem|em)?(?![\w.%])", flat)
        ]
        if kind == "width" and not side and found:  # one to four values, clockwise
            found = [found[i] for i in {1: (0,) * 4, 2: (0, 1) * 2, 3: (0, 1, 2, 1)}.get(
                len(found), (0, 1, 2, 3))]  # fmt: skip
            widths.update(zip(names, found, strict=True))
        elif kind != "color":
            none = re.search(r"\b(?:none|hidden)\b", flat)
            if found or none:
                widths.update(dict.fromkeys(sides, 0.0 if none else found[0]))
        words = r"^\s*(?:(?:\d*\.?\d+(?:px|rem|em)?|solid|dashed|dotted|double|none)\s*)+"
        hue = value if kind == "color" else "" if kind else re.sub(words, "", value)
        if hue.strip():
            hues.update(dict.fromkeys(sides, hue))
    side = thicker(widths)
    if side and "transparent" not in hues[side]:
        return f"border-{side} {widths[side]:g}px", coloured(hues[side])
    for m in re.finditer(
        r"inset\s+(-?[\d.]+)(?:px)?\s+(-?[\d.]+)(?:px)?(?:\s+0(?:px)?){0,2}\s+([^-\d,;\s][^,;]*)",
        decls,
    ):
        x, y = abs(float(m.group(1))), abs(float(m.group(2)))
        if min(x, y) == 0 and 3 <= max(x, y) <= 12:
            return "inset shadow on one side", coloured(m.group(3))
    return None


def css_strip(decls: str) -> tuple[str, bool] | None:
    """The same edge drawn as a thin absolute element along one side."""
    fill = re.search(r"background(?:-color|-image)?\s*:\s*([^;]+)", decls)
    if not fill or not re.search(r"position\s*:\s*absolute", decls):
        return None
    thin = r"\s*:\s*(?:[3-9]|1[0-2])px"
    zero = {
        k
        for k in ("top", "bottom", "left", "right", "inset", "inset-block", "inset-inline")
        if re.search(rf"(?<![\w-]){k}\s*:\s*-?[0-2](?:px)?\s*(?:;|$)", decls)
    }
    if "inset" in zero or re.search(r"(?<![\w-])inset\s*:\s*0(?:px)?\s+\S", decls):
        zero |= {"top", "bottom", "left", "right"}
    zero |= {"top", "bottom"} if "inset-block" in zero else set()
    zero |= {"left", "right"} if "inset-inline" in zero else set()
    tall = {"top", "bottom"} <= zero or re.search(r"\bheight\s*:\s*100%", decls)
    wide = {"left", "right"} <= zero or re.search(r"\bwidth\s*:\s*100%", decls)
    if (tall and zero & {"left", "right"} and re.search(rf"(?<![\w-])width{thin}", decls)) or (
        wide and zero & {"top", "bottom"} and re.search(rf"(?<![\w-])height{thin}", decls)
    ):
        return "strip along one side", coloured(fill.group(1))
    return None


def class_edge(bases: list[str]) -> tuple[str, bool] | None:
    """`css_edge` and `css_strip` for Tailwind classes, prefixes already removed."""
    for b in bases:
        if b.startswith("shadow-[") and (edge := css_edge(b[8:-1].replace("_", " "))):
            return edge
    thin = r"(?:1|1\.5|2|\[[3-9]px\])"
    has = set(bases)
    fill = next((b[3:] for b in bases if b.startswith("bg-")), None)
    if fill and "absolute" in has and "cursor-" not in " ".join(bases):
        tall = "inset-y-0" in has or ("top-0" in has and has & {"bottom-0", "h-full"})
        wide = "inset-x-0" in has or ("left-0" in has and has & {"right-0", "w-full"})
        if (
            tall
            and has & {"left-0", "right-0", "start-0", "end-0"}
            and any(re.fullmatch(rf"w-{thin}", b) for b in bases)
        ) or (
            wide
            and has & {"top-0", "bottom-0"}
            and any(re.fullmatch(rf"h-{thin}", b) for b in bases)
        ):
            return "strip along one side", coloured(fill)
    if has & {"rounded-full", "animate-spin"}:
        return None
    sides = {"l": "l", "s": "l", "r": "r", "e": "r", "t": "t", "b": "b", "x": "lr", "y": "tb"}
    widths, own, colors = dict.fromkeys("lrtb", 0.0), set(), []
    for general in (True, False):  # `border` first, then the sides it leaves open
        for b in bases:
            m = re.fullmatch(r"border(?:-([lrtbsexy]))?(?:-(?:(\d+)|\[([\d.]+)(px|rem)\]))?", b)
            if not m or (m.group(1) is None) != general:
                continue
            width = float(m.group(2) or m.group(3) or 1) * (16 if m.group(4) == "rem" else 1)
            for k in sides.get(m.group(1), "lrtb"):
                widths[k] = max(width, widths[k] if k in own else 0)
                own |= set() if general else {k}
    side = thicker(widths)
    if not side:
        return None
    for b in bases:
        m = re.fullmatch(r"border-(?![lrtbsexy]?-?(?:\d|\[[\d.])|[lrtbsexy]$)([lrtbsexy]-)?(.+)", b)
        if not m or m.group(2) in ("solid", "dashed", "dotted", "double", "none", "collapse"):
            continue
        if not m.group(1) or side in sides[m.group(1)[0]]:
            colors.append((not m.group(1), m.group(2).strip("[]")))
    color = min(colors)[1] if colors else "gray"  # a colour set for the side itself wins
    what = f"border-{side} {widths[side]:g}px"
    return None if "transparent" in color else (what, coloured(color))


def style_decls(attrs: str) -> str:
    """The inline style of a tag as CSS, from HTML or from a JSX object."""
    m = re.search(r"(?<![\w:-])style\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", attrs)
    if m:
        return m.group(1) or m.group(2) or ""
    m = re.search(r"(?<![\w:-]):?style\s*=\s*\{\{((?:[^{}]|\{[^{}]*\})*)\}\}", attrs)
    out = ""
    for key, a, b, c, num in re.findall(
        r"(\w+)\s*:\s*(?:\"([^\"]*)\"|'([^']*)'|`([^`]*)`|([\d.]+))", m.group(1) if m else ""
    ):
        name = re.sub(r"[A-Z]", lambda u: "-" + u.group(0).lower(), key)
        out += f"{name}:{a or b or c or num + 'px'};"
    return out


def css_blocks(src: str) -> Iterator[tuple[int, str, str]]:
    """(offset, selector, own declarations) of every rule, nested ones included."""
    stack: list[list] = []
    text, start = "", 0
    for m in re.finditer(r"[^{};]*[{};]", src):
        part, end = m.group(0)[:-1], m.group(0)[-1]
        if end == "{":
            selector = re.split(r"<style[^>]*>", part)[-1].strip()
            stack.append([m.end(), selector, ""])
        elif stack:
            stack[-1][2] += part + ";"
            if end == "}":
                start, text, decls = stack.pop()
                yield start, text, decls


def scan_text(
    text: str, suffix: str, seen_in: tuple[str, ...] = ()
) -> tuple[list[dict], list[dict]]:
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

    def edge_found(pos: int, edge: tuple[str, bool], rounded: bool, where: str = "") -> None:
        what, hue = edge
        add("S05", pos, f"{what} {where}", "fail" if hue or rounded else "review")

    eyebrows, tiles, used = [], [], []
    h1 = re.search(r"<h1\b", src)
    navs = [m.span() for m in re.finditer(r"<nav\b[\s\S]*?</nav>", src)]
    for m in TAG.finditer(src) if markup else ():
        tag, tokens = m.group(1), class_tokens(m.group(2))
        bases = [base(t) for t in tokens]
        joined, style = " ".join(bases), style_decls(m.group(2))
        rounded = bool(re.search(r"\brounded(?!-none)", joined) or RADIUS.search(style))
        # a colour that comes only on hover or focus is an answer to the pointer, not a stripe
        still = [
            base(t)
            for t in tokens
            if not re.search(r"(?:hover|focus[\w-]*|active)(?:/\w+)?:|data-|aria-", t)
        ]
        edge = class_edge(still) or css_edge(style) or css_strip(style)
        if (
            edge
            # a line beside a quotation, or at the open item of a menu, is a convention
            and (rounded or not (re.search(r"quote", tag + joined, re.I) or "italic" in bases))
            and tag not in NO_BOX
            and not {"active", "is-active", "current", "selected"} & set(tokens)
            # a link or a list with a line beside it is a tab or a timeline, unless it is a card
            and (rounded or tag not in ("a", "ol"))
            and not any(a < m.start() < b for a, b in navs)
            and not re.search(r"aria-current|role=.tab\b|data-state", m.group(2))
            and (
                edge[0].startswith("strip")
                or re.search(r"[a-z.]*(?:Card|Alert|Panel|Paper|Tile|Callout|Box)", tag)
                or re.search(r"\b(?:rounded|shadow|bg-|p[xylrtbse]?-\d)", joined)
                or re.search(r"border-radius|box-shadow|background|padding", style)
            )
        ):
            edge_found(m.start(), edge, rounded)
        if not tokens:
            continue
        used += tokens
        if (
            tag not in ("th", "button", "Button")
            and "uppercase" in bases
            and re.search(r"\btracking-(?:wide|wider|widest|\[(?!-))", joined)
            and not re.search(r"\btext-(?:xl|\dxl)\b", joined)  # a headline, not a label
        ):
            eyebrows.append((m.start(), "uppercase " + next(b for b in bases if "tracking-" in b)))
        if (
            h1
            and h1.start() - 800 < m.start() < h1.start()
            and tag not in ("button", "input", "img", "nav", "header")
            and not any(a < m.start() < b for a, b in navs)
            and "rounded-full" in bases
            and re.search(r"\bpx-[\d\[]", joined)
            and re.search(r"\btext-(?:xs\b|sm\b|\[1[0-4]px\])", joined)
        ):
            add("S02", m.start(), "rounded-full " + tag)
        sized = re.search(r"\bsize-(?:8|9|1\d)\b", joined) or (
            re.search(r"\bh-(?:8|9|1\d)\b", joined) and re.search(r"\bw-(?:8|9|1\d)\b", joined)
        )
        tinted = re.search(r"\bbg-[a-z-]+-(?:50|100|200)\b|\bbg-[\w-]+/(?:5|10|15|20)\b", joined)
        loud = re.search(r"\b(?:bg|from)-[a-z]+-[4-7]00\b(?!/)", joined)
        if (tinted or loud) and re.search(r"\brounded-(?:md|\d?[lx]+g?|full)\b", joined):
            inner = src[m.end() : m.end() + 400].split("</", 1)[0]  # its own content only
            only = r"\s*<(?:svg|(?!Image\b|Avatar)[A-Z][\w.]*\b[^<]*/>)\s*"
            padded = re.search(r"\bp-(?:2|2\.5|3|4)(?![\w.])", joined) and re.fullmatch(only, inner)
            if (sized and ICON.search(inner)) or padded:
                tiles.append((m.start(), (tinted or loud).group(0), bool(tinted)))
        if any("testimonial" in t.lower() for t in tokens):
            add("S07", m.start(), "quote block")

    blocks = [b for b in css_blocks(src) if b[1]]
    by_class: dict[str, str] = {}  # `.card.late` gets its padding and corners from `.card`
    for _, selector, decls in blocks:
        for name in re.findall(r"\.([\w-]+)", selector):
            by_class[name] = by_class.get(name, "") + ";" + decls
    for pos, selector, decls in blocks:
        spacing = re.search(r"letter-spacing\s*:\s*([^;}]+)", decls)
        if (
            re.search(r"text-transform\s*:\s*uppercase", decls)
            and spacing
            and not re.match(r"(?:-|0[a-z%]*\s*$|normal)", spacing.group(1).strip())
            and not re.search(
                r"font-size\s*:\s*(?:[2-9]\d|\d{3})px|font-size\s*:\s*[2-9][\d.]*r?em", decls
            )
            and not re.search(r"\bth\b|thead|\bbtn|button", selector)
        ):
            # one rule is one label, unless the pages show the class or the tag twice
            last = re.findall(r"([.]?)([\w-]+)", selector.split(",")[0]) or [("", "")]
            mark, name = next((x for x in reversed(last) if x[0]), last[-1])
            find = rf"(?<![\w-]){re.escape(name)}(?![\w-])" if mark else rf"<{re.escape(name)}\b"
            pages = [re.sub(r"<style[\s\S]*?</style>", "", src)] if markup else seen_in
            uses = sum(len(re.findall(find, page)) for page in pages)
            for _ in range(2 if uses >= 2 else 1):
                eyebrows.append(
                    (pos, "text-transform:uppercase letter-spacing " + selector.strip())
                )
        names = re.findall(r"\.([\w-]+)", selector)
        box = decls + ";" + ";".join(by_class[n] for n in names)
        pseudo = re.search(r":(?:before|after)\b", selector)
        edge = css_strip(decls) if pseudo else css_edge(decls)
        rounded = bool(RADIUS.search(box))
        if (
            edge
            and not MARKED_SIDE.search(selector)
            and (rounded or not re.search(r"quote|\bq\b", selector))
            and not re.search(r"border-radius\s*:\s*50%|(?<![\w-])width\s*:\s*0", box)
            and (pseudo or re.search(r"border-radius|box-shadow|background|padding", box))
        ):
            edge_found(pos, edge, rounded, selector)

    icons = re.search(
        r"[\"']lucide-(?:react|vue|svelte|vue-next)[\"']|@lucide/|class=[\"']lucide\b", src
    )
    if icons:
        add("S14", icons.start(), "lucide")
    for pos, what in eyebrows:
        add("S01", pos, what, "fail" if len(eyebrows) >= 2 else "review")
    hues = set()
    for _, what, _ in tiles:
        hue = re.sub(r"^(?:bg|from)-|-\d+$|/\d+$|-\d+/\d+$", "", what)
        hues.add("grey" if GREY_NAME.search(hue) else hue)
    for pos, what, tint in tiles:
        if tint or len(hues) >= 2:  # one strong tile is a logo or a brand choice
            add("S03", pos, what, "fail" if len(hues) >= 2 else "review")

    if markup:
        figures = [
            (m.start(1), m.group(1).strip())
            for m in DATA.finditer(src)
            if FIGURE.fullmatch(m.group(1).strip()) and not m.group(1).strip().isdigit()
        ]
        for m in re.finditer(r">\s*([^<>{}\n]{1,24}?)\s*<", src):
            node = html.unescape(m.group(1)).strip()
            plain = re.fullmatch(r"\d{1,4}", node)  # step numbers, years, small counts
            if src.startswith("<td", src.rfind("<", 0, m.start() + 1)) and not re.search(
                r"[$€£¥]", node
            ):
                continue  # a table cell is data, not a boast
            if node and not plain and FIGURE.fullmatch(node):
                figures.append((m.start(1), node))
        for pos, node in figures if len(figures) >= 3 else ():
            add("S13" if re.search(r"[$€£¥]", node) else "S06", pos, node)
        for m in re.finditer(r"<blockquote\b|\bid=[\"'][^\"']*testimonial", src):
            add("S07", m.start(), "quote block")
        for code, pattern in (
            ("S07", QUOTE_BY),
            ("S08", RATING),
            ("S09", CLAIM),
            ("S10", PLACEHOLDER),
        ):
            # a hint inside an empty field is no leftover
            hints = re.sub(r"\bplaceholder=([\"'])[^\"']*\1", lambda h: " " * len(h.group(0)), src)
            for m in pattern.finditer(hints if code == "S10" else src):
                add(code, m.start(), re.sub(r"<[^>]+>|\{[^{}]*\}", " ", m.group(0)))

    seen, unique = set(), []
    for f in sorted(found, key=lambda f: (f["line"], f["code"])):
        # several figures on one line are several claims
        key = (f["code"], f["line"], f["what"] if f["code"] in ("S06", "S13") else "")
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique, waivers


def traceable(reason: str, origin: Path) -> bool:
    """A waiver names a rule file that exists, or says the owner supplied the content."""
    if len(reason.split()) < 3:
        return False
    if (
        re.search(r"\b(?:owner|user|client|customer)\b", reason, re.I)
        and re.search(
            r"\b(?:suppl|confirm|provid|gave|given|approv|ask|said|says|want|cho)", reason, re.I
        )
        and not re.search(r"\b(?:not|never|no|nobody|un\w+)\b|n't\b", reason, re.I)
    ):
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
                and not SKIP_DIRS.intersection(f.relative_to(p).parts)
                and not SKIP_NAME.search(f.name + "/".join(f.parts))
            ]
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(f"no such file or directory: {p}")
    if not files:
        raise FileNotFoundError(f"no UI files under {', '.join(map(str, paths))}")
    findings, waived, texts = [], [], {}
    for f in files:
        try:
            texts[f] = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    pages = tuple(t for f, t in texts.items() if f.suffix.lower() not in (".css", ".scss"))
    for f, text in texts.items():
        found, waivers = scan_text(text, f.suffix.lower(), pages)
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
    assert codes == {"S01", "S02", "S03", "S05", "S06", "S07", "S09", "S10"}, codes

    def edges(text: str, suffix: str = ".html") -> list[str]:
        return [f["level"] for f in scan_text(text, suffix)[0] if f["code"] == "S05"]

    for box in (
        '<div class="border-l-4 border-red-500 p-4">x</div>',
        '<div class="rounded-lg border border-l-4 border-l-primary p-4">x</div>',
        '<div class="rounded-lg border-l-4 border-gray-300 p-4">x</div>',
        '<div class="rounded-lg border-t-4 border-[var(--brand)] p-4">x</div>',
        '<li class="shadow-[inset_4px_0_0_#e11d48] p-3">x</li>',
        '<div class="absolute inset-y-0 left-0 w-1 bg-indigo-500"></div>',
        '<div class="relative before:absolute before:inset-y-0 before:left-0 before:w-1 before:bg-red-500">x</div>',
        '<div style="border-left:4px solid var(--warn);padding:12px">x</div>',
        '<blockquote class="rounded-xl border-l-4 border-indigo-500 bg-white p-6">x</blockquote>',
        "<style>.c{padding:9px;border-radius:8px}.c.late{border-left:4px solid var(--late)}</style>",
        "<style>.c::before{position:absolute;top:0;bottom:0;left:0;width:4px;background:#e11d48}</style>",
        "<style>.c{padding:9px;box-shadow:inset 0 3px 0 #2563eb}</style>",
        "<style>.c{padding:9px;border-style:solid;border-width:1px 1px 1px 4px;border-color:#e11d48}</style>",
        "<style>.c::before{position:absolute;inset-block:0;left:0;width:4px;background:linear-gradient(#f0f,#0ff)}</style>",
        """<div :class="['border-l-4', 'border-red-500']" class="p-4">x</div>""",
        '<Card className="border-l-4 border-l-blue-500">x</Card>',
        '<div class="rounded-lg border-4 border-l-8 border-red-500 p-4">x</div>',
        '<div class="rounded-lg border-l-[12px] border-red-500 p-4">x</div>',
        '<div class="rounded-lg md:border-l-[4px] border-red-500 p-4">x</div>',
        '<p style="border-radius:0.5rem;border-left:4px solid #ccc;padding:12px">x</p>',
        "<style>.c{border-left:4px solid red;padding:9px;&:hover{color:red}}</style>",
        "<style>.card-link{padding:12px;border-left:4px solid #e11d48}</style>",
        "<style>.c{padding:9px;border:1px solid #ddd;border-left-width:5px;border-left-color:#2563eb}</style>",
    ):
        assert edges(box) == ["fail"], (box, edges(box))
    jsx_box = '<p style={{ borderLeft: "4px solid #f00", padding: 12 }}>x</p>'
    assert edges(jsx_box, ".tsx") == ["fail"]
    late = '<p className={`p-4 ${late ? "border-l-4 border-red-500" : ""}`} style={{ width: `${p}%` }}>x</p>'
    assert edges(late, ".tsx") == ["fail"]
    for grey in ("gray-300", "slate-300", "zinc-200"):
        assert edges(f'<div class="border-l-4 border-{grey} p-4">x</div>') == ["review"], grey
    for fine in (
        '<blockquote class="border-l-4 border-gray-300 pl-4">x</blockquote>',
        '<nav><a class="border-l-4 border-blue-600 bg-blue-50 px-4">x</a></nav>',
        '<div class="rounded-lg border-4 border-blue-600 p-4">x</div>',
        '<li class="border-l-4 border-transparent px-3">x</li>',
        '<th class="border-b-4 border-gray-300 p-2">x</th>',
        '<div class="rounded-lg border-l-4 border-r-4 border-red-500 p-4">x</div>',
        '<footer class="border-t-4 border-indigo-600 py-12">x</footer>',
        '<a class="active border-b-4 border-blue-600 px-4">x</a>',
        '<ol class="border-l-4 border-indigo-200 pl-6"><li>x</li></ol>',
        "<style>.x::before{position:absolute;top:0;bottom:0;left:50%;width:4px;background:red}</style>",
        "<style>.c{padding:9px;border-left:4px solid red;border-right:4px solid red}</style>",
        '<div class="rounded-lg border border-l-2 border-gray-200 p-4">x</div>',
        '<i class="border-4 border-t-4 border-t-blue-600 rounded-full animate-spin p-2"></i>',
        "<style>.spin{border:4px solid #eee;border-top:4px solid #2563eb;border-radius:50%}</style>",
        "<style>.arrow{width:0;border-left:6px solid transparent;border-top:6px solid #333;padding:0}</style>",
        "<style>.tab.active{border-bottom:3px solid #2563eb;padding:8px}</style>",
        "<style>.c{padding:9px;box-shadow:inset 0 1px 2px #0002}</style>",
        "<style>.c{padding:9px;box-shadow:inset -4px 0 6px -4px rgb(0 0 0 / 5%)}</style>",
        '<div class="absolute inset-y-0 left-0 w-1 cursor-col-resize hover:bg-primary/30"></div>',
    ):
        assert edges(fine) == [], (fine, edges(fine))
    tile = '<i class="h-10 w-10 rounded-lg bg-{}-50"><svg></svg></i>'
    levels = lambda *h: [f["level"] for f in scan_text("\n".join(map(tile.format, h)), ".html")[0]]  # noqa: E731
    assert levels("indigo", "indigo") == ["review"] * 2 and levels("indigo", "pink") == ["fail"] * 2
    assert levels("slate", "zinc") == ["review"] * 2  # two greys are one quiet colour
    solid = '<i class="h-10 w-10 rounded-lg bg-{}-500"><svg></svg></i>'
    tiles = lambda *h: [f["level"] for f in scan_text("".join(map(solid.format, h)), ".html")[0]]  # noqa: E731
    assert tiles("blue") == [] and tiles("blue", "pink") == ["fail"]  # one is a logo
    assert levels("blue", "blue") == ["review"] * 2
    same = '<i class="size-10 rounded-lg bg-blue-50"><svg></svg></i><b class="size-10 rounded-lg bg-blue-500/10"><Users/></b>'
    assert {f["level"] for f in scan_text(same, ".tsx")[0]} == {"review"}  # two shades, one hue
    padded = '<div className="p-2 bg-blue-100 rounded-lg"><Users className="h-4" /></div>\n'
    pair = padded + padded.replace("blue", "pink")
    assert [f["level"] for f in scan_text(pair, ".tsx")[0]] == ["fail"] * 2
    people = '<div className="size-10 rounded-full bg-red-50">AB</div><Badge>x</Badge>\n'
    people += (
        people.replace("red", "blue")
        + '<div className="size-10 rounded-full bg-sky-50"><Image src={a} /></div>'
    )
    assert scan_text(people, ".tsx")[0] == []  # initials and photos are not icon tiles
    hints = '<input placeholder="you@example.com"><input placeholder="John Doe">'
    assert scan_text(hints, ".html")[0] == []
    stats = 'const s = [{ value: "10,000+" }, { value: "99%" }, { price: "$29/mo" }];'
    assert [f["code"] for f in scan_text(stats, ".tsx")[0]] == ["S06", "S06", "S13"]
    cells = "<td>1,200</td><td>2.5</td><td>3x</td>"
    assert scan_text(cells, ".html")[0] == []
    link = '<nav><a class="rounded-full px-4 text-sm">Log in</a></nav><h1>x</h1>'
    assert scan_text(link, ".html")[0] == []
    liked = '<h1>Ship <em class="bg-clip-text text-transparent">it</em></h1><a class="shadow-lg shadow-indigo-500/40">Go</a>'
    assert scan_text(liked, ".html")[0] == []
    bound = "<h1>Welcome back, {userName}</h1>\n<section><h2>Your numbers</h2></section>"
    assert scan_text(bound, ".tsx")[0] == []  # a bound name is not a placeholder
    literal = '<h1>Welcome back,{" "}<span className="x">Dana</span></h1>'
    assert [f["code"] for f in scan_text(literal, ".tsx")[0]] == ["S10"]
    icons = 'import { Menu } from "lucide-react";\nexport const A = () => <Menu />;\n'
    assert [(f["code"], f["level"]) for f in scan_text(icons, ".tsx")[0]] == [("S14", "review")]
    buttons = '<button class="uppercase tracking-wide">Save</button>\n' * 2
    assert scan_text(buttons, ".html")[0] == []  # a button is not an eyebrow
    clean = """<body><h1>Bike repair in Bristol</h1><!-- <p class="uppercase tracking-wide">x</p> -->
<table><th class="text-xs uppercase tracking-wider">Service</th></table>
<p>Full service, two working days. &pound;85.</p><p class="uppercase tracking-wide">Open today</p>
<div class="h-10 w-10 rounded-full bg-slate-100">AB</div><pre><blockquote>x</blockquote></pre>
<span>1</span><span>2</span><span>3</span><p>Copyright 2026</p></body>"""
    found = scan_text(clean, ".html")[0]
    assert [f["level"] for f in found] == ["review"], found  # one lone label is not a pattern
    css = ".eyebrow{text-transform:uppercase;letter-spacing:.12em}"
    once, twice = '<p class="eyebrow">a</p>', '<p class="eyebrow">a</p><p class="eyebrow">b</p>'
    for pages, level in (((), "review"), ((once,), "review"), ((twice,), "fail")):
        assert [f["level"] for f in scan_text(css, ".css", pages)[0]][-1:] == [level], pages
    tight = '<h2 class="uppercase tracking-[-0.02em]">A</h2>' * 2
    assert scan_text(tight, ".html")[0] == []
    assert scan_text(".a{text-transform:uppercase;letter-spacing:-.02em}", ".css")[0] == []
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
        for untraceable in (
            "S01",
            "S01 it looks fine to me",
            "S01 see nowhere.md for the rule",
            "S01 the user card looks better",
            "S01 the owner never confirmed this",
        ):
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
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 1 if report["summary"]["fail"] else 3 if report["summary"]["verify"] else 0


if __name__ == "__main__":
    sys.exit(main())
