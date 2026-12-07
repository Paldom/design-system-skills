#!/usr/bin/env python3
"""Lint UI source against a project's design tokens and component map.

Rules:
  DS001 raw-color             hex / rgb() / hsl() literal instead of a token
  DS002 arbitrary-value       Tailwind arbitrary value such as w-[7px] or bg-[#abcdef]
  DS003 raw-dimension         px/rem length in margin*, padding*, gap, border-radius, font-size
  DS004 deprecated-component  import or JSX use of a component the map marks deprecated
  DS005 unknown-token         var(--name) that no token source defines
  DS006 deprecated-token      var(--name) or theme class of a deprecated token
  DS007 contrast              a config "contrast" pair below its WCAG 2.2 ratio

Token sources: DTCG 2025.10 JSON (--tokens), CSS files defining custom properties (--css-vars).
Config (default design-system/lint.json; paths are relative to the working directory):
  {"tokens": [], "cssVariables": [], "componentMap": "", "include": [], "exclude": [],
   "cssVarPrefix": "", "allowColors": [{"value": "#25D366", "reason": "why"}],
   "contrast": [{"fg": "color.ink", "bg": "color.paper", "min": 4.5}]}
`ds_lint.py render SNAPSHOT.json ...` checks what a browser rendered instead of source text. A
snapshot is what snapshot.js (next to this script) returns when evaluated in the page, one per
viewport width. Same token sources, same config:
  DS101 rendered colour (text, background, border) that no token has
  DS102 font family that no token names        DS103 declared font missing: a fallback shows
  DS104 font size off the scale                DS105 corner radius off the scale
  DS106 text on its real background below WCAG 2.2 AA (4.5:1, 3:1 for large text)
  DS107 page wider than its viewport           DS108 small target crowded by another
  DS109 image without alt                      DS110 control without an accessible name
`ds_lint.py init [--dir design-system] [--force]` copies this script, snapshot.js and a starter
lint.json into the repo and prints the command CI should run. `--hook` is for an agent's post-edit hook:
from $CLAUDE_PROJECT_DIR (if set) it lints only the file the stdin event names, onto stderr.
Exit codes: 0 clean, 1 violations, 2 usage error or unreadable config. With --hook: 2 for
violations, 0 for everything else, so a half-configured repo never blocks an edit.
"""

import argparse
import colorsys
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from bisect import bisect_right
from itertools import pairwise
from pathlib import Path
from typing import NoReturn

SELF = Path(__file__).resolve()
DEFAULT_CONFIG = "design-system/lint.json"
STYLESHEETS = {".css", ".scss", ".less", ".html"}  # a bare number is not a px length in these
EXTS = STYLESHEETS | {".jsx", ".tsx", ".js", ".ts", ".vue", ".svelte", ".astro"}
SKIP_DIRS = {"node_modules", "dist", "build", ".next", "coverage", ".git"}
KEYS = ("file", "line", "col", "rule", "literal", "message", "suggest")  # one finding, in order
OFF_PALETTE = "off-palette: no token has this value"

# ponytail: regex scan, not a CSS/JSX parser. Ceilings: `#123` in prose or an anchor reads as a
# colour; named colours, oklch() and color-mix() are not seen; lengths inside calc()/clamp() are
# skipped; a `/*` in a template literal still opens a comment (a quoted string does not: STRING
# matches first and is kept). Upgrade path: a tokenizer per language, once wrong results cost more.
STRING = r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
COMMENT = re.compile(rf"({STRING})|/\*.*?\*/|<!--.*?-->|(?:^|(?<=\s))//[^\n]*", re.S | re.M)
NUM = r"(\d*\.?\d+)"
COLOUR = re.compile(
    r"(?<![\w&.])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])"
    rf"|\b(rgb|hsl)a?\(\s*{NUM}(deg|%)?[\s,]+{NUM}%?[\s,]+{NUM}%?\s*(?:[,/]\s*{NUM}(%)?)?\s*\)",
    re.I,
)
DIMENSION = re.compile(rf"-?{NUM}(px|rem)")
ALIAS = re.compile(r"\{([^{}]+)\}")
VAR_ONLY = re.compile(r"(?:[a-z-]+:)?var\(\s*(--[\w-]+)\s*(?:,[^()]*)?\)")
VAR_REF = re.compile(r"\bvar\(\s*(--[\w-]+)")
PROP_DEF = re.compile(r"(?<![\w-])(--[\w-]+)[\"'\]]*\s*:\s*([^;{}]*)")
TOKEN_CSS = re.compile(r"@theme\b|:root\s*\{(?:[^{}]*?(?<![\w-])--[\w-]+\s*:){5}")  # for `init`
DEPRECATED = re.compile(r"\bdeprecated\b", re.I)
# Rendered sizes and radii are held to the tokens that are sizes and radii, told by their names.
SIZE_TOKEN = re.compile(r"font-?size|text|typo|(?:^|-)type(?:-|$)", re.I)
RADIUS_TOKEN = re.compile(r"radius|radii|rounded|corner", re.I)
HASHED_FONT = re.compile(r"^__(.+?)_[0-9a-f]{6,}$")  # a build-time name such as __Inter_d65c78
NOT_A_FAMILY = re.compile(
    r"size|weight|style|stretch|feature|variation|variant|height|spacing", re.I
)
CLASS_START, CLASS_END = r"(?<![^\s\"'`:!])", r"(?![^\s\"'`/!;])"
ARBITRARY = re.compile(rf"{CLASS_START}(-?[a-z][a-z0-9-]*?)-\[([^\]\s]+)\]{CLASS_END}(?!/[\w.-]*:)")
UTILS = "bg|text|border(?:-[trblxyse])?|ring|outline|fill|stroke|divide|from|via|to|shadow"
PROP = (
    r"(?:margin|padding)(?:-[a-z-]+|[A-Z][A-Za-z]+)?|(?:grid-)?(?:row-|column-)?gap|rowGap"
    r"|columnGap|border(?:-[a-z]+-[a-z]+)?-radius|border[A-Za-z]*Radius|font-size|fontSize"
)
DECLARATION = re.compile(rf"(?<![\w$@.-])({PROP})[\"']?\s*:\s*[\"'`]?([^;{{}}\n,(\"'`]*)")
LENGTH = re.compile(rf"(?<![\w.$@\[])(?<!\w-){NUM}(px|rem)?(?![\w.%\]])")


def die(message: str) -> NoReturn:
    print(f"ds_lint: error: {message}", file=sys.stderr)
    raise SystemExit(2)  # usage or config error


def read_text(path: str | Path) -> str:
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        die(f"cannot read {path}: {exc.strerror or exc}")


def read_json(path: str | Path) -> dict:
    try:
        data = json.loads(read_text(path))
    except ValueError as exc:
        die(f"{path} is not valid JSON: {exc}")
    return data if isinstance(data, dict) else die(f"{path}: expected a JSON object")


def safe(text: object, limit: int = 60) -> str:
    """Untrusted text made printable: one line, no control characters, bounded length."""
    flat = "".join(c for c in " ".join(str(text).split()) if c.isprintable())
    return flat if len(flat) <= limit else flat[: limit - 3] + "..."


def strip_comments(text: str) -> str:
    """Blank out comments but keep every newline, so line and column numbers stay true."""
    return COMMENT.sub(lambda m: m.group(1) or re.sub(r"[^\n]", " ", m.group()), text)


def to_hex(*channels: object) -> str:
    """`#rrggbb` from 0..1 channels; a fourth (alpha) channel is kept only when not opaque."""
    nums = [c if isinstance(c, (int, float)) else 0 for c in channels]  # DTCG allows "none"
    digits = "".join(f"{int(min(max(n, 0), 1) * 255 + 0.5):02x}" for n in nums)
    return "#" + (digits[:6] if digits[6:] in ("", "ff") else digits)


def parse_colour(text: str) -> str | None:
    """Canonical `#rrggbb[aa]` of a hex / rgb() / hsl() literal, so equal colours compare equal."""
    m = COLOUR.fullmatch(text.strip())
    if not m:
        return None
    fn, a, unit, b, c, alpha, pct = m.groups()
    if not fn:
        digits = m.group()[1:]
        digits = digits if len(digits) > 4 else "".join(d * 2 for d in digits)
        return to_hex(*(int(digits[i : i + 2], 16) / 255 for i in range(0, len(digits), 2)))
    x, y, z = float(a), float(b), float(c)
    if fn.lower() == "hsl":
        rgb = colorsys.hls_to_rgb(x / 360 % 1, z / 100, y / 100)
    else:
        rgb = tuple(v / (100 if unit == "%" else 255) for v in (x, y, z))
    return to_hex(*rgb, 1.0 if alpha is None else float(alpha) / (100 if pct else 1))


def classify(text: str) -> tuple[str | None, str | None]:
    """(kind, canonical value) of a CSS value: a colour, a px/rem length, or neither."""
    if colour := parse_colour(text):
        return "color", colour
    if m := DIMENSION.fullmatch(text.strip()):
        return "dimension", f"{float(m.group(1)):g}{m.group(2)}"
    return None, None


def contrast(a: str, b: str) -> float:
    """WCAG 2.2 contrast ratio of two canonical colours."""
    # ponytail: alpha is ignored; composite over the background first if translucent tokens matter.
    lum = []
    for colour in (a, b):
        rgb = (int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        lum.append(0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2])
    return (max(lum) + 0.05) / (min(lum) + 0.05)


def var_name(path: str, prefix: str = "") -> str:
    """CSS custom property of a token path: `color.green.700` -> `--color-green-700`."""
    path = path.strip("{} ")
    parts = [prefix.strip("-"), path.replace(".", "-")]
    return path if path.startswith("--") else "--" + "-".join(filter(None, parts))


def add_token(
    tokens: dict, name: str, deprecated: object, alias: str | None, css: str, font: bool = False
) -> None:
    """Register a token; the first definition of a name wins, a deprecation note sticks."""
    kind, value = (None, None) if alias else classify(css)
    if font and not alias and kind is None and css.strip():  # a font stack: every family in it
        kind, value = "font", tuple(p.strip(" \"'").lower() for p in css.split(",") if p.strip())
    note = "deprecated token" + (f": {safe(deprecated, 80)}" if isinstance(deprecated, str) else "")
    tok = tokens.setdefault(name, {"kind": kind, "value": value, "alias": alias, "retired": ""})
    tok["retired"] = tok["retired"] or (note if deprecated else "")


def dtcg_css(value: object) -> str:
    """CSS text of a DTCG `$value`: a colour object becomes a hex, a dimension object `4px`."""
    if not isinstance(value, dict):
        return str(value)  # pre-2025.10 string form: "#3f6212", "4px"
    if "unit" in value:
        return f"{value.get('value')}{value['unit']}"
    alpha, comps = to_hex(0, 0, 0, value.get("alpha", 1))[7:], value.get("components")
    if isinstance(value.get("hex"), str):
        return value["hex"] + alpha
    if value.get("colorSpace") == "srgb" and isinstance(comps, list) and len(comps) == 3:
        return to_hex(*comps) + alpha
    return ""  # another colour space without a hex: the name is known, the value is not


def load_dtcg(
    node: dict, prefix: str, tokens: dict, path: tuple = (), dep: object = None, typ: object = None
) -> None:
    """Register every token below a DTCG 2025.10 group under its CSS custom property name."""
    # ponytail: the shape of `$value` decides colour vs dimension; the inherited `$type` is kept
    # only to know a font family. `$ref` and `$extends` are not followed. Add them when a token
    # file relies on them.
    dep, typ = node.get("$deprecated", dep), node.get("$type", typ)
    if "$value" not in node:
        for key, child in node.items():
            if isinstance(child, dict) and not key.startswith("$"):
                load_dtcg(child, prefix, tokens, (*path, key), dep, typ)
        return
    value, name = node["$value"], var_name(".".join(path), prefix)
    parts = [(name, value, typ == "fontFamily")]
    if isinstance(value, dict) and ("fontFamily" in value or "fontSize" in value):
        # a typography token: its family and its size are checked on their own
        parts.append((f"{name}-font-family", value.get("fontFamily"), True))
        parts.append((f"{name}-font-size", value.get("fontSize"), False))
    for part_name, part, font in parts:
        ref = ALIAS.fullmatch(part.strip()) if isinstance(part, str) else None
        css = ", ".join(map(str, part)) if isinstance(part, list) else dtcg_css(part)
        if part is not None:
            alias = var_name(ref.group(1), prefix) if ref else None
            add_token(tokens, part_name, dep, alias, css, font)


def load_css(path: str, tokens: dict) -> None:
    """Register every custom property a CSS file defines (`:root`, theme selectors, `@theme`)."""
    raw = read_text(path)
    text, last = strip_comments(raw), -1  # last: the line of the previous definition
    notes = [c for c in COMMENT.finditer(raw) if not c.lastindex and DEPRECATED.search(c.group())]
    marked = {raw.count("\n", 0, c.end()) for c in notes}  # lines where such a comment ends
    # ponytail: first definition wins, so a dark-theme override keeps the light value. Keep a
    # value per selector if per-theme matching is ever needed.
    for m in PROP_DEF.finditer(text):
        line = text.count("\n", 0, m.start())
        dep = line in marked or (line - 1 in marked and last != line - 1)
        value, last = m.group(2).replace("!important", "").strip(), line
        ref = VAR_ONLY.fullmatch(value)
        font = "font" in m.group(1).lower() and not NOT_A_FAMILY.search(m.group(1))
        add_token(tokens, m.group(1), dep, ref and ref.group(1), value, font)


def resolve(tokens: dict, name: str) -> tuple[str | None, str | None]:
    """Follow an alias chain to its (kind, value); a cycle or a dangling alias gives neither."""
    seen = set()
    while (tok := tokens.get(name)) and tok["alias"] and name not in seen:
        seen.add(name)
        name = tok["alias"]
    return (tok["kind"], tok["value"]) if tok and not tok["alias"] else (None, None)


def verdict(names: list[str], otherwise: str) -> tuple[str, list[str]]:
    """Name the exact-match tokens, or say there is none. Never a "nearest" value."""
    refs = [f"var({n})" for n in names]
    return ("same value as " + ", ".join(refs) if refs else otherwise), refs


def component(entry: object) -> tuple | None:
    """(name, pattern, message, suggest) for a deprecated component-map entry, else None."""
    code = entry.get("code") if isinstance(entry, dict) else None
    if not isinstance(code, dict) or entry.get("status") != "deprecated" or not code.get("name"):
        return None
    name, new = re.escape(str(code["name"])), entry.get("replacedBy")
    path = rf"|[\"'](?P<path>{re.escape(str(code['import']))})[\"']" if code.get("import") else ""
    clause = rf"\bimport\b[\w\s{{}},*$(]{{0,4000}}?(?:\b(?P<name>{name})\b{path})"  # bounded scan
    pattern = re.compile(rf"{clause}|<(?P<tag>{name})(?![\w-])")
    message = "deprecated component" + (f"; use {safe(new)}" if new else "")
    return str(code["name"]), pattern, message, [safe(new)] if new else []


def lint_text(file: str, raw: str, ctx: dict) -> list[dict]:
    """Findings for one source file; only the matched literal is echoed, never a source line."""
    tokens, same, out, text = ctx["tokens"], ctx["same"], [], strip_comments(raw)
    starts = [0, *(m.end() for m in re.finditer("\n", text))]  # offset of every line start

    def hit(pos: int, rule: str, literal: str, message: str, suggest: list[str]) -> None:
        line = bisect_right(starts, pos)
        row = (file, line, pos - starts[line - 1] + 1, rule, safe(literal), message, suggest)
        out.append(dict(zip(KEYS, row, strict=True)))

    def arbitrary(m: re.Match) -> str:  # DS002; blanks the span so DS001 cannot report it twice
        utility, value = m.groups()
        ref = VAR_ONLY.fullmatch(value)
        if ref and ref.group(1) in tokens:
            return m.group()
        colour = parse_colour(value.split(":")[-1].replace("_", " "))
        names = same.get(("color", colour), [])
        # ponytail: assumes `--color-NAME` tokens are Tailwind theme colours (true for v4 @theme).
        classes = [f"{utility}-{n[8:]}" for n in names if n.startswith("--color-")]
        why = verdict(names, OFF_PALETTE)[0] if colour else "use a theme class"
        use = f": use {' or '.join(classes)}" if classes else ""
        hit(m.start(), "DS002", m.group(), f"arbitrary value; {why}{use}", classes)
        return " " * len(m.group())

    text = ARBITRARY.sub(arbitrary, text) if "-[" in text else text  # skip the costliest pass
    for m in COLOUR.finditer(text):  # DS001
        if (colour := parse_colour(m.group())) not in ctx["allow"]:
            why, refs = verdict(same.get(("color", colour), []), OFF_PALETTE)
            hit(m.start(), "DS001", m.group(), f"raw colour; {why}", refs)
    # ponytail: a bare number is px outside stylesheets, so MUI `sx` multipliers are reported too.
    bare, scale = "" if Path(file).suffix.lower() in STYLESHEETS else "px", ", ".join(ctx["scale"])
    off_scale = f"off-scale: no dimension token has this value (scale: {scale})"
    for m in DECLARATION.finditer(text) if scale else ():  # DS003
        for n in LENGTH.finditer(m.group(2)):
            unit = n.group(2) or bare
            if unit and float(n.group(1)):
                names = same.get(("dimension", f"{float(n.group(1)):g}{unit}"), [])
                why, refs = verdict(names, off_scale)
                where = f"raw length in {safe(m.group(1), 30)}; {why}"
                hit(m.start(2) + n.start(), "DS003", n.group(), where, refs)
    for name, pattern, message, suggest in ctx["components"]:  # DS004: once per file, import first
        for m in sorted(pattern.finditer(text), key=lambda x: x.lastgroup == "tag")[:1]:
            hit(m.start(m.lastgroup), "DS004", name, message, suggest)
    local = {m.group(1) for m in PROP_DEF.finditer(text)}
    for m in VAR_REF.finditer(text):  # DS005 / DS006
        name, tok = m.group(1), tokens.get(m.group(1))
        if tok is None and name not in local and name[2:].split("-")[0] in ctx["segments"]:
            message = "custom property is not a token (not defined in any token source)"
            hit(m.start(1), "DS005", name, message, [])
        elif tok and tok["retired"]:
            hit(m.start(1), "DS006", name, tok["retired"], [])
    for m in ctx["retired"].finditer(text):  # DS006 through a theme class
        hit(m.start(), "DS006", m.group(), tokens["--color-" + m.group(1)]["retired"], [])
    return out


def walk(root: str) -> list[str]:
    """Files under root (or root itself, if a file), without vendored or build folders."""
    found = [root] if os.path.isfile(root) else []
    for base, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        found += [os.path.join(base, name) for name in sorted(names)]
    return found


def setup(args: argparse.Namespace) -> dict:
    """Read the config and the token sources: what the source lint and the render check share."""
    cfg_path = args.config or (DEFAULT_CONFIG if os.path.isfile(DEFAULT_CONFIG) else None)
    cfg = read_json(cfg_path) if cfg_path else {}

    def listed(key: str, kind: type = str) -> list:
        value = cfg.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, kind) for v in value):
            die(f'{cfg_path}: "{key}" must be a list of {"paths" if kind is str else "objects"}')
        return value

    token_files = [*listed("tokens"), *args.tokens]
    css_files = [*listed("cssVariables"), *args.css_vars]
    if not token_files and not css_files:
        die(
            "no token source: pass --tokens FILE (DTCG JSON) and/or --css-vars FILE (CSS custom "
            f'properties), or list them as "tokens" / "cssVariables" in {DEFAULT_CONFIG}'
        )
    prefix, tokens = str(cfg.get("cssVarPrefix") or ""), {}
    for path in token_files:
        load_dtcg(read_json(path), prefix, tokens)
    for path in css_files:
        load_css(path, tokens)
    same = {}  # (kind, value) -> live token names, semantic aliases first
    for name in sorted(tokens, key=lambda n: (tokens[n]["alias"] is None, n)):
        if (found := resolve(tokens, name))[1] and not tokens[name]["retired"]:
            same.setdefault(found, []).append(name)
    allowed = listed("allowColors", dict)
    allow = {parse_colour(str(entry.get("value", ""))) for entry in allowed}
    if None in allow or not all(str(entry.get("reason") or "").strip() for entry in allowed):
        die(f'{cfg_path}: every "allowColors" entry needs a colour "value" and a "reason"')
    ctx = {"cfg": cfg, "cfg_path": cfg_path, "listed": listed, "prefix": prefix}
    return ctx | {
        "tokens": tokens,
        "same": same,
        "allow": allow,
        "sources": token_files + css_files,
    }


def lint(args: argparse.Namespace, only: str | None = None) -> list[dict]:
    """Load the config and the token sources, then collect every finding (hook: one file's)."""
    ctx, findings = setup(args), []
    cfg, cfg_path, listed, prefix = (ctx[k] for k in ("cfg", "cfg_path", "listed", "prefix"))
    tokens, same = ctx["tokens"], ctx["same"]
    for pair in () if only else listed("contrast", dict):  # DS007
        need = pair.get("min", 4.5)
        sides = [resolve(tokens, var_name(str(pair.get(k, "")), prefix)) for k in ("fg", "bg")]
        if not isinstance(need, (int, float)) or any(kind != "color" for kind, _ in sides):
            die(f'{cfg_path}: "contrast" wants two colour tokens and a number: {json.dumps(pair)}')
        ratio = contrast(sides[0][1], sides[1][1])
        if ratio < need:  # compared unrounded; shown floored so a failure never reads as a pass
            message = f"contrast {int(ratio * 100) / 100:.2f}:1 is below the required {need:g}:1"
            row = (cfg_path, 1, 1, "DS007", safe(f"{pair['fg']} on {pair['bg']}"), message, [])
            findings.append(dict(zip(KEYS, row, strict=True)))
    map_path = args.map or cfg.get("componentMap")
    cmap = read_json(map_path) if map_path else {"version": 1}
    if cmap.get("version") != 1 or not isinstance(cmap.get("components", []), list):
        die(f'{map_path}: expected a version 1 component map with a "components" list')
    old = [re.escape(n[8:]) for n, t in tokens.items() if t["retired"] and n[:8] == "--color-"]
    lengths = [value for kind, value in same if kind == "dimension"]
    ctx["components"] = [c for c in map(component, cmap.get("components", [])) if c]
    ctx["scale"] = sorted(lengths, key=lambda v: (v.endswith("rem"), float(v.rstrip("pxrem"))))
    ctx["segments"] = {n[2:].split("-")[0] for n in tokens}
    ctx["retired"] = re.compile(rf"{CLASS_START}(?:{UTILS})-({'|'.join(old) or '(?!)'}){CLASS_END}")
    seen = {os.path.realpath(p) for p in ctx["sources"]}  # token sources are not linted
    excluded = tuple(p.removeprefix("./") for p in listed("exclude"))
    for root in args.paths or listed("include") or ["."]:  # ponytail: a hook run walks these too
        if not os.path.exists(root):
            die(f"path not found: {root}")
        for raw in walk(root):
            path, real = Path(os.path.relpath(raw)), os.path.realpath(raw)
            wanted = path.suffix.lower() in EXTS and ".min." not in path.name and real not in seen
            if wanted and only in (None, real) and not path.as_posix().startswith(excluded):
                seen.add(real)
                findings += lint_text(path.as_posix(), read_text(raw), ctx)
    return findings


def mix(top: str, under: str) -> str:
    """A translucent `#rrggbbaa` laid over an opaque colour: what the eye gets."""
    a = int(top[7:9], 16) / 255
    blend = (int(top[i : i + 2], 16) * a + int(under[i : i + 2], 16) * (1 - a) for i in (1, 3, 5))
    return "#" + "".join(f"{int(c + 0.5):02x}" for c in blend)


def render(args: argparse.Namespace) -> tuple[list[dict], list[str]]:
    """Findings and notes for snapshots of a rendered page (snapshot.js), against the tokens."""
    ctx = setup(args)
    same = ctx["same"]
    palette = {value for kind, value in same if kind == "color"} | ctx["allow"]
    fonts = {name for kind, value in same if kind == "font" for name in value}

    def lengths(
        named: re.Pattern,
    ) -> list[str]:  # the dimension tokens whose name says what they are
        found = [v for (kind, v), names in same.items() if kind == "dimension"]
        return [v for v in found if any(named.search(n) for n in same["dimension", v])]

    sizes, radii = lengths(SIZE_TOKEN), lengths(RADIUS_TOKEN)
    findings, notes, widths, first = [], [], [], {}
    if not args.paths:
        die("render: pass the JSON files that snapshot.js returned, one per view and width")
    for path in args.paths:
        if os.path.isfile(path) and os.path.getsize(path) > 2_000_000:
            die(f"{path}: too large to be a snapshot")
        snap = read_json(path)
        if isinstance(snap.get("error"), str):
            die(f"{path}: snapshot.js failed in the page: {safe(snap['error'], 120)}")
        if snap.get("v") != 1 or not isinstance(snap.get("text"), list):
            die(f"{path}: not a snapshot from snapshot.js (version 1)")

        def rows(name: str, snap: dict = snap) -> list[dict]:  # a snapshot is untrusted data
            listed = snap.get(name)
            return [g for g in listed if isinstance(g, dict)] if isinstance(listed, list) else []

        def num(value: object, default: float = 0) -> float:
            real = isinstance(value, (int, float)) and not isinstance(value, bool)
            return float(value) if real and math.isfinite(value) else default

        if not rows("text"):
            die(f"{path}: holds no text style, so it is not a snapshot of a rendered page")
        root = num(snap.get("rootFont"), 16) or 16

        def off_scale(px: float, scale: list[str], root: float = root) -> bool:
            steps = [float(v[:-3]) * root if v.endswith("rem") else float(v[:-2]) for v in scale]
            return bool(steps) and not any(abs(px - step) < 0.06 for step in steps)

        def hit(rule: str, literal: str, message: str, group: dict | None = None, path=path):
            count = num((group or {}).get("n"), 1)
            more = f" and {count - 1:g} more" if count > 1 else ""
            where = f"; at {safe(group.get('sel'), 90)}{more}" if group else ""
            # One defect is one finding: a later snapshot that shows it too is named on it.
            key = (rule, literal) if rule < "DS108" else (rule, literal, where)
            if key in first:
                first[key][1].update({path} - {first[key][0]["file"]})
            else:
                row = (path, 0, 0, rule, safe(literal), message + where, [])
                first[key] = (dict(zip(KEYS, row, strict=True)), set())
                findings.append(first[key][0])

        stray, clear, unsure, checked = {}, 0, 0, set()
        for role, name in (("text", "text"), ("background", "fill"), ("border", "edge")):
            for g in rows(name):  # DS101
                colour = parse_colour(str(g.get("color")))
                clear += bool(colour and len(colour) > 7)
                if colour and len(colour) == 7 and colour not in palette:
                    stray.setdefault(colour, (role, g))
        for colour, (role, g) in stray.items():
            message = f"rendered {role} colour is off-palette: no token has this value"
            hit("DS101", colour, message, g)
        for g in rows("text"):
            size = num(g.get("size"))
            family = HASHED_FONT.sub(lambda m: m.group(1).replace("_", " "), str(g.get("font", "")))
            family = family.lower()
            if fonts and family and family not in fonts:  # DS102
                declared = ", ".join(sorted(fonts))
                hit("DS102", family, f"font family is not in the tokens ({declared})", g)
            elif fonts and g.get("available") is False:  # DS103, once per family
                hit("DS103", family, "the browser does not have this font: a fallback shows", g)
            if size and off_scale(size, sizes) and size not in checked:  # DS104
                hit("DS104", f"{size:g}px", "font size is off-scale: no font-size token has it", g)
            checked.add(size)
            fg, bg = parse_colour(str(g.get("color"))), parse_colour(str(g.get("bg")))
            if g.get("inactive") is True:
                continue  # WCAG exempts the text of disabled controls
            if not fg or not bg or len(bg) > 7:
                unsure += 1
                continue
            pair = "a pair of token colours: the palette is the owner's"
            pair = pair if fg in palette and bg in palette else "not a pair of token colours"
            fg = mix(fg, bg) if len(fg) > 7 else fg
            # Large text: 18pt, or 14pt bold. ponytail: weight 700 stands for bold; CJK is not told apart.
            need = 3 if size >= 24 or (size >= 18.66 and num(g.get("weight"), 400) >= 700) else 4.5
            ratio = contrast(fg, bg)
            if ratio < need:  # DS106, shown floored like DS007 so a failure never reads as a pass
                shown = f"contrast {int(ratio * 100) / 100:.2f}:1 is below the required {need:g}:1"
                hit("DS106", f"{fg} on {bg}", f"{shown} for {size:g}px text ({pair})", g)
        for g in rows("radius"):  # DS105
            if off_scale(num(g.get("px")), radii):
                message = "corner radius is off-scale: no radius token has it"
                hit("DS105", f"{num(g.get('px')):g}px", message, g)
        width, scroll = num(snap.get("width")), num(snap.get("scrollWidth"))
        widths.append(width)
        if width and scroll > width + 1:  # DS107
            wide = snap.get("widest") if isinstance(snap.get("widest"), dict) else {}
            where = (
                f"; the widest element is {safe(wide.get('sel'), 90)}" if wide.get("sel") else ""
            )
            literal = f"{scroll:g}px in a {width:g}px viewport"
            hit("DS107", literal, "the page scrolls sideways at this width" + where)
        for g in rows("small"):  # DS108
            literal = f"{num(g.get('w')):g}x{num(g.get('h')):g}"
            hit("DS108", literal, "target under 24 by 24 CSS px, with another target that close", g)
        for g in rows("noAlt"):  # DS109
            hit(
                "DS109",
                "img",
                "image has no alt attribute (a decorative one takes an empty alt)",
                g,
            )
        for g in rows("noName"):  # DS110
            hit("DS110", "control", "control has no accessible name", g)
        levels = [h for h in snap.get("headings") or [] if isinstance(h, int)]
        said = [
            (
                unsure,
                f"contrast not measured for {unsure} text style(s): the colour behind is unknown",
            ),
            (clear, f"{clear} translucent colour(s) not compared with the palette"),
            (levels.count(1) != 1, f"{levels.count(1)} h1 heading(s) on the page"),
            (any(b - a > 1 for a, b in pairwise(levels)), "a heading level is skipped"),
            (
                snap.get("truncated") is True,
                "more styles than a snapshot holds: findings are incomplete",
            ),
            (snap.get("fontsLoading") is True, "fonts were still loading: take the snapshot again"),
        ]
        notes += [f"{path}: {text}" for flag, text in said if flag]
    for finding, also in first.values():
        if also:
            finding["message"] += "; also in " + ", ".join(sorted(also))
    if not fonts:
        notes.append("no font family token: fonts not checked (DS102, DS103)")
    if not sizes:
        notes.append("no token is named as a font size: font sizes not checked (DS104)")
    if not radii:
        notes.append("no token is named as a radius: corner radii not checked (DS105)")
    if not any(0 < w <= 320 for w in widths):
        notes.append(
            "no snapshot 320 CSS px wide or narrower: reflow at the WCAG width not checked"
        )
    return findings, notes


def init(argv: list[str]) -> int:
    """Copy this script and a starter lint.json into the repo, so CI can gate without the skill."""
    parser = argparse.ArgumentParser(prog="ds_lint.py init", description=init.__doc__)
    parser.add_argument("--dir", default="design-system", help="target (default: %(default)s)")
    parser.add_argument("--force", action="store_true", help="overwrite a ds_lint.py that differs")
    args = parser.parse_args(argv)
    script, config = Path(args.dir, "ds_lint.py"), Path(args.dir, "lint.json")
    current = script.exists() and script.read_bytes() == SELF.read_bytes()
    if script.exists() and not current and not args.force:
        die(f"{script} exists and differs from this script; pass --force to overwrite it")
    script.parent.mkdir(parents=True, exist_ok=True)
    if not current:
        script.write_bytes(SELF.read_bytes())
    shot = SELF.with_name("snapshot.js")  # the page-side half of `render`
    if shot.exists() and (args.force or not script.with_name(shot.name).exists()):
        script.with_name(shot.name).write_bytes(shot.read_bytes())
    if not config.exists():
        found = [Path(os.path.relpath(p)).as_posix() for p in walk(".")]
        sheets = [p for p in found if p.endswith(".css") and ".min." not in p]
        css = [p for p in sheets if TOKEN_CSS.search(strip_comments(read_text(p)))]
        maps = [p for p in found if p.endswith("component-map.json")]
        starter = {"tokens": [p for p in found if p.endswith(".tokens.json")], "cssVariables": css}
        starter |= {"componentMap": maps[0]} if maps else {}
        starter |= {"include": ["src"] if os.path.isdir("src") else ["."], "exclude": []}
        starter |= {"allowColors": [], "contrast": []}
        config.write_text(json.dumps(starter, indent=2) + "\n", encoding="utf-8")
    print(f"python3 {script.as_posix()} --config {config.as_posix()}")
    return 0


# Self-test fixture: a line `== path` starts a file. EXPECTED is the text report for it.
FIXTURE = """\
== ds/base.tokens.json
{"color": {"$type": "color", "white": {"$value": {"colorSpace": "srgb", "components": [1, 1, 1]}},
  "green": {"700": {"$value": {"colorSpace": "srgb", "components": [0.2471, 0.3843, 0.0706], "hex": "#3f6212"}}},
  "p3": {"$value": {"colorSpace": "display-p3", "components": [1, 0, 0]}}, "brand": {"$value": "{color.green.700}"},
  "cta": {"$value": "{color.brand}"}, "old": {"$value": "{color.white}", "$deprecated": "use color.brand"}},
 "size": {"$type": "dimension", "1": {"$value": {"value": 4, "unit": "px"}}, "2": {"$value": {"value": 8, "unit": "px"}}}}
== ds/component-map.json
{"version": 1, "components": [{"status": "deprecated", "replacedBy": "Card", "code": {"name": "OldCard", "import": "@/ui/OldCard"}}]}
== ds/lint.json
{"tokens": ["ds/base.tokens.json"], "cssVariables": ["src/theme.css"], "componentMap": "ds/component-map.json", "include": ["src"],
 "exclude": ["src/legacy/"], "allowColors": [{"value": "#25D366", "reason": "third-party brand colour"}],
 "contrast": [{"fg": "color.cta", "bg": "color.white"}, {"fg": "--color-subtle", "bg": "color.white", "min": 7}]}
== src/theme.css
@theme { --color-subtle: #78716c; --radius-card: 0.5rem;
  /* deprecated: use subtle */
  --color-dim: var(--color-subtle); }
== src/App.tsx
import { OldCard } from "@/ui/OldCard";
export const App = () => ( // #123456 and w-[3px] in a comment are ignored
  <OldCard className="w-[7px] md:bg-[#78716c] bg-[var(--color-cta)] [&>svg]:size-4 data-[state=open]:p-2 min-[640px]:flex text-dim"
    style={{ color: "#3F6212", background: "#25d366", borderColor: "rgb(1, 2, 3)", padding: 7, marginTop: "8px", gap: 0,
      outline: "var(--color-old)" }} />);
== src/a.css
.a { color: var(--color-ghost); margin: 0 auto 4px; font-size: 1rem; }
.b { --color-local: var(--color-cta); color: var(--color-local); width: var(--radix-popper-width); border-radius: 0; }
== src/ok.tsx
export const Ok = () => <Card className="p-4 bg-subtle" style={{ gap: 0, color: "var(--color-cta)" }} />;
"""
EXPECTED = """\
ds/lint.json:1:1 DS007 --color-subtle on color.white: contrast 4.79:1 is below the required 7:1
src/App.tsx:1:10 DS004 OldCard: deprecated component; use Card
src/App.tsx:3:23 DS002 w-[7px]: arbitrary value; use a theme class
src/App.tsx:3:34 DS002 bg-[#78716c]: arbitrary value; same value as var(--color-subtle): use bg-subtle
src/App.tsx:3:123 DS006 text-dim: deprecated token
src/App.tsx:4:22 DS001 #3F6212: raw colour; same value as var(--color-brand), var(--color-cta), var(--color-green-700)
src/App.tsx:4:69 DS001 rgb(1, 2, 3): raw colour; off-palette: no token has this value
src/App.tsx:4:93 DS003 7: raw length in padding; off-scale: no dimension token has this value (scale: 4px, 8px, 0.5rem)
src/App.tsx:4:108 DS003 8px: raw length in marginTop; same value as var(--size-2)
src/App.tsx:5:21 DS006 --color-old: deprecated token: use color.brand
src/a.css:1:17 DS005 --color-ghost: custom property is not a token (not defined in any token source)
src/a.css:1:48 DS003 4px: raw length in margin; same value as var(--size-1)
src/a.css:1:64 DS003 1rem: raw length in font-size; off-scale: no dimension token has this value (scale: 4px, 8px, 0.5rem)
13 violation(s) in 3 file(s)
"""

# A second token file and one snapshot for `render`: each DS1xx rule once, and what it must skip
# (an allowed colour, the text of a disabled control, a translucent fill, an unknown backdrop).
TYPE_TOKENS = {
    "radius": {"$type": "dimension", "md": {"$value": {"value": 8, "unit": "px"}}},
    "font": {"$type": "fontFamily", "body": {"$value": ["Inter", "sans-serif"]}},
    "type": {"body": {"$type": "typography", "$value": {"fontFamily": "{font.body}",
        "fontSize": {"value": 1, "unit": "rem"}, "fontWeight": 400, "lineHeight": 1.5}}},
}  # fmt: skip
SNAPSHOT = {
    "v": 1, "page": "/", "width": 360, "scrollWidth": 372, "rootFont": 16, "headings": [1, 3],
    "text": [
        {"sel": "main > h1", "n": 1, "color": "#3f6212", "bg": "#ffffff", "font": "__Inter_d65c78", "available": False, "size": 16, "weight": 600},
        {"sel": "main > p.note", "n": 4, "color": "#78716c80", "bg": "#ffffff", "font": "Inter", "available": False, "size": 13, "weight": 400},
        {"sel": "footer > small", "n": 2, "color": "#0a0a0a", "bg": None, "font": "Georgia", "available": True, "size": 8, "weight": 400},
        {"sel": "form > button", "n": 1, "color": "#25d366", "bg": "#ffffff", "font": "Inter", "available": False, "size": 16, "weight": 400, "inactive": True},
        {"sel": "main > h2", "n": 1, "color": "#78716c", "bg": "#3f6212", "font": "Inter", "available": False, "size": 24, "weight": 400},
    ],
    "fill": [{"sel": "div.card", "n": 3, "color": "#f5f5f4"}, {"sel": "div.veil", "n": 1, "color": "#00000080"}],
    "edge": [{"sel": "div.card", "n": 3, "color": "#78716c"}],
    "radius": [{"sel": "div.card", "n": 3, "px": 8}, {"sel": "button.go", "n": 1, "px": 6}],
    "small": [{"sel": "nav > a.icon", "n": 1, "w": 20, "h": 20}],
    "noAlt": [{"sel": "main > img", "n": 1}],
    "noName": [{"sel": "nav > a.icon", "n": 1}],
}  # fmt: skip
RENDERED = """\
shots/a.json DS101 #0a0a0a: rendered text colour is off-palette: no token has this value; at footer > small and 1 more; also in shots/b.json
shots/a.json DS101 #f5f5f4: rendered background colour is off-palette: no token has this value; at div.card and 2 more; also in shots/b.json
shots/a.json DS102 georgia: font family is not in the tokens (inter, sans-serif); at footer > small and 1 more; also in shots/b.json
shots/a.json DS103 inter: the browser does not have this font: a fallback shows; at main > h1; also in shots/b.json
shots/a.json DS104 13px: font size is off-scale: no font-size token has it; at main > p.note and 3 more; also in shots/b.json
shots/a.json DS104 8px: font size is off-scale: no font-size token has it; at footer > small and 1 more; also in shots/b.json
shots/a.json DS104 24px: font size is off-scale: no font-size token has it; at main > h2; also in shots/b.json
shots/a.json DS105 6px: corner radius is off-scale: no radius token has it; at button.go; also in shots/b.json
shots/a.json DS106 #bbb8b5 on #ffffff: contrast 1.97:1 is below the required 4.5:1 for 13px text (not a pair of token colours); at main > p.note and 3 more; also in shots/b.json
shots/a.json DS106 #78716c on #3f6212: contrast 1.47:1 is below the required 3:1 for 24px text (a pair of token colours: the palette is the owner's); at main > h2; also in shots/b.json
shots/a.json DS107 372px in a 360px viewport: the page scrolls sideways at this width
shots/a.json DS108 20x20: target under 24 by 24 CSS px, with another target that close; at nav > a.icon; also in shots/b.json
shots/a.json DS109 img: image has no alt attribute (a decorative one takes an empty alt); at main > img; also in shots/b.json
shots/a.json DS110 control: control has no accessible name; at nav > a.icon; also in shots/b.json
note: shots/a.json: contrast not measured for 1 text style(s): the colour behind is unknown
note: shots/a.json: 2 translucent colour(s) not compared with the palette
note: shots/a.json: a heading level is skipped
note: shots/b.json: contrast not measured for 1 text style(s): the colour behind is unknown
note: shots/b.json: 2 translucent colour(s) not compared with the palette
14 violation(s) in 1 file(s); 5 note(s) on what was not checked
"""


def self_test() -> int:
    """Inline checks on throwaway fixtures: every rule, the exceptions and the exit codes."""
    assert parse_colour("#F00") == parse_colour("hsl(0, 100%, 50%)") == "#ff0000"
    assert parse_colour("#3F621280") == parse_colour("rgb(63 98 18 / 50%)") == "#3f621280"
    assert parse_colour("#12345") is None and abs(contrast("#000000", "#808080") - 5.3172) < 1e-4
    parts = re.split(r"^== (.+)\n", FIXTURE, flags=re.M)[1:]
    files = dict(zip(parts[::2], parts[1::2], strict=True))
    for ignored in ("src/legacy/x.css", "src/node_modules/y.css", "src/z.min.css"):
        files[ignored] = ".x { color: #123456; }\n"  # excluded prefix, vendored folder, minified
    with tempfile.TemporaryDirectory() as tmp:

        def run(*argv: str, stdin: str = "") -> tuple[int, str]:
            cmd, pipes = [sys.executable, str(SELF), *argv], {"capture_output": True, "text": True}
            done = subprocess.run(cmd, cwd=tmp, input=stdin, check=False, **pipes)
            return done.returncode, done.stdout or done.stderr

        def variant(**extra: object) -> int:
            alt = {"tokens": ["ds/base.tokens.json"], "include": ["src/ok.tsx"], **extra}
            Path(tmp, "ds/alt.json").write_text(json.dumps(alt), encoding="utf-8")
            return run("--config", "ds/alt.json")[0]

        def hook(rel: str, *argv: str) -> tuple[int, str]:  # a post-edit event for one file
            event = {"tool_input": {"file_path": str(Path(tmp, rel))}}
            return run("--hook", *argv, stdin=json.dumps(event))

        for rel, content in files.items():
            Path(tmp, rel).parent.mkdir(parents=True, exist_ok=True)
            Path(tmp, rel).write_text(content, encoding="utf-8")
        cfg = ("--config", "ds/lint.json")
        assert run(*cfg) == (1, EXPECTED), run(*cfg)[1]
        report = json.loads(run(*cfg, "--json")[1])
        hints = {v["literal"]: v["suggest"] for v in report["violations"]}
        tally = " ".join(f"{k}={v}" for k, v in report["summary"]["by_rule"].items())
        assert tally == "DS001=2 DS002=2 DS003=4 DS004=1 DS005=1 DS006=2 DS007=1", tally
        assert tuple(report["violations"][0]) == KEYS and report["summary"]["violations"] == 13
        assert hints["#3F6212"][0] == "var(--color-brand)" and hints["OldCard"] == ["Card"]
        assert hints["bg-[#78716c]"] == ["bg-subtle"] and hints["--color-ghost"] == []
        both = ("--tokens", "ds/base.tokens.json", "--css-vars", "src/theme.css")
        assert variant() == 0 and run("src/ok.tsx", *both)[0] == 0  # clean
        assert run("src")[0] == 2 and run("nope", *both)[0] == 2  # no token source; no such path
        assert variant(allowColors=[{"value": "#abc"}]) == 2  # an exception without a reason
        assert variant(contrast=[{"fg": "color.nope", "bg": "color.white"}]) == 2  # unknown token
        assert variant(contrast=[{"fg": "color.p3", "bg": "color.white"}]) == 2  # not sRGB
        in_css = [line for line in EXPECTED.splitlines(keepends=True) if line.startswith("src/a.")]
        assert hook("src/a.css", *cfg) == (2, "".join(in_css))  # that file only, on stderr
        assert hook("src/ok.tsx", *cfg) == (0, "") and hook("src/legacy/x.css", *cfg) == (0, "")
        assert hook("src/theme.css", *cfg) == (0, "") and run("--hook", *cfg, stdin="{")[0] == 0
        assert hook("src/a.css")[0] == 0 and hook("src/a.css", "--config", "nope.json")[0] == 0
        code, out = run("init", "--dir", "ci")
        starter = json.loads(Path(tmp, "ci/lint.json").read_text(encoding="utf-8"))
        assert (code, out) == (0, "python3 ci/ds_lint.py --config ci/lint.json\n"), out
        assert starter["tokens"] == ["ds/base.tokens.json"] and starter["include"] == ["src"]
        assert starter["cssVariables"] == ["src/theme.css"] and "componentMap" in starter
        assert Path(tmp, "ci/snapshot.js").exists() == SELF.with_name("snapshot.js").exists()
        Path(tmp, "ci/ds_lint.py").write_text("# edited\n", encoding="utf-8")  # now it differs
        assert run("init", "--dir", "ci")[0] == 2 and run("init", "--dir", "ci", "--force")[0] == 0
        assert Path(tmp, "ci/ds_lint.py").read_bytes() == SELF.read_bytes()
        narrow = SNAPSHOT | {"width": 320, "scrollWidth": 320, "headings": [1, 2]}  # same page
        for rel, doc in (("ds/type.tokens.json", TYPE_TOKENS), ("shots/a.json", SNAPSHOT)):
            Path(tmp, rel).parent.mkdir(parents=True, exist_ok=True)
            Path(tmp, rel).write_text(json.dumps(doc), encoding="utf-8")
        Path(tmp, "shots/b.json").write_text(json.dumps(narrow), encoding="utf-8")
        shots = ("render", "shots/a.json", "shots/b.json", *cfg, "--tokens", "ds/type.tokens.json")
        assert run(*shots) == (1, RENDERED), run(*shots)[1]
        report = json.loads(run(*shots, "--json")[1])
        assert report["summary"]["violations"] == 14 and len(report["notes"]) == 5
        assert run("render", *cfg)[0] == 2 and run("render", "ds/lint.json", *cfg)[0] == 2
        Path(tmp, "shots/e.json").write_text('{"v": 1, "error": "TypeError: x"}', encoding="utf-8")
        assert run("render", "shots/e.json", *cfg)[0] == 2  # the page-side script failed
        clean = {
            "v": 1,
            "width": 320,
            "scrollWidth": 320,
            "headings": [1],
            "text": SNAPSHOT["text"][:1],
        }
        clean["text"][0] |= {"available": True}
        Path(tmp, "shots/c.json").write_text(json.dumps(clean), encoding="utf-8")
        assert run(shots[0], "shots/c.json", *shots[3:]) == (0, "0 violation(s) in 0 file(s)\n")
    print("self-test ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["init"]:
        return init(argv[1:])
    rendered, argv = argv[:1] == ["render"], argv[argv[:1] == ["render"] :]
    head, _, rest = (__doc__ or "").partition("\n\n")
    raw, many = argparse.RawDescriptionHelpFormatter, {"action": "append", "default": []}
    parser = argparse.ArgumentParser(description=head, epilog=rest, formatter_class=raw)
    add = parser.add_argument
    add("paths", nargs="*", metavar="PATH", help="files or folders to lint (overrides `include`)")
    parser.usage = "%(prog)s [render] [PATH ...] [options]  (after `render`: snapshot JSON files)"
    add("--config", metavar="FILE", help=f"JSON config (default: {DEFAULT_CONFIG}, if present)")
    add("--tokens", metavar="FILE", **many, help="DTCG tokens JSON; repeatable, adds to the config")
    add("--css-vars", metavar="FILE", **many, help="CSS defining custom properties; repeatable")
    add("--map", metavar="FILE", help="component map JSON, version 1 (overrides the config's)")
    add("--json", action="store_true", help="print the findings as JSON")
    add("--hook", action="store_true", help="lint the file of a post-edit hook event on stdin")
    add("--self-test", action="store_true", help="run the built-in checks and exit")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    try:  # hook: one Claude Code PostToolUse event, {"tool_input": {"file_path": ...}}
        event = json.load(sys.stdin) if args.hook and not sys.stdin.isatty() else {}
        only = os.path.realpath(event["tool_input"]["file_path"]) if args.hook else None
        os.chdir((args.hook and os.environ.get("CLAUDE_PROJECT_DIR")) or ".")  # config paths' base
        findings, notes = render(args) if rendered else (lint(args, only), [])
    except (ValueError, LookupError, TypeError, SystemExit):
        if not args.hook:
            raise
        return 0  # no usable event or a half-configured repo: never block an edit on that
    findings.sort(key=lambda f: (f["file"], f["line"], f["col"], f["rule"]))
    rules, files = [f["rule"] for f in findings], len({f["file"] for f in findings})
    if args.json and not args.hook:
        by_rule = {rule: rules.count(rule) for rule in sorted(set(rules))}
        summary = {"violations": len(findings), "files": files, "by_rule": by_rule}
        report = {"violations": findings, "summary": summary} | (
            {"notes": notes} if rendered else {}
        )
        print(json.dumps(report, indent=2))
    else:
        for f in findings:  # a rendered finding has no line: the selector is in its message
            line = ("{file}:{line}:{col}" if f["line"] else "{file}").format(**f)
            line += " {rule} {literal}: {message}".format(**f)
            print(line, file=sys.stderr if args.hook else sys.stdout)
        for note in notes:
            print(f"note: {note}")
        if not args.hook:
            unchecked = f"; {len(notes)} note(s) on what was not checked" if notes else ""
            print(f"{len(findings)} violation(s) in {files} file(s){unchecked}")
    return (2 if args.hook else 1) if findings else 0


if __name__ == "__main__":
    sys.exit(main())
