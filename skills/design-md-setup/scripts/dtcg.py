#!/usr/bin/env python3
"""Convert design tokens to the DTCG Design Tokens Format 2025.10 and validate them.

Usage:
  dtcg.py validate FILE [--with FILE ...] [--json]
  dtcg.py upgrade IN.json [-o OUT.json]
  dtcg.py from-css IN.css [--out-dir DIR] [--name base]
  dtcg.py from-design DESIGN.md [-o OUT.json]
  dtcg.py color "<css color>"
  dtcg.py --self-test

validate  prints `<token.path>: <CODE> <message>` per finding, then `N error(s), M warning(s)`;
          --with FILE adds a file whose tokens count as alias targets (a theme beside its base).
upgrade   Style Dictionary / Tokens Studio / early-draft values -> 2025.10; what cannot be
          converted stays as it was, reported on stderr as `<path>: cannot convert <reason>`.
from-css  custom properties -> DIR/<name>.tokens.json, one more file per theme block and a
          resolver; stderr: `skipped --name: <value> (<reason>)` for a value with no DTCG form,
          `note --name: <value> (var() fallback ignored)` for a fallback that was dropped.
from-design  the tokens a DESIGN.md front matter declares (colors, rounded, spacing, typography)
          -> one token file, group names kept; stderr as for from-css. Other groups are named,
          not converted. A typography entry short of the five DTCG fields becomes separate tokens.
color     prints the `$value` object of one CSS colour (named colours: resolve by hand).

Codes: T001 no resolvable $type, T002 unknown $type, T003 wrong shape for the type (a legacy
string: run upgrade), T004 unit not allowed, T005 alias or $extends target missing, T006 alias
targets a group, T007 circular alias, T008 illegal name, T009 (warning) unknown $ property or
unchecked $ref, T010 colour field invalid, T011 invalid fontWeight, T012 composite field missing
or mistyped, T013 token with children or group member that is not an object.

Exit codes: 0 ok, 1 violations found or nothing convertible, 2 usage or unreadable input.
Standard library only. Input is read as data: nothing in it is executed or fetched.
"""

import argparse
import colorsys
import contextlib
import io
import json
import math
import re
import sys
import tempfile
from pathlib import Path

UNITS = {"dimension": ("px", "rem"), "duration": ("ms", "s")}
UNIT_TYPE = {unit: typ for typ, units in UNITS.items() for unit in units}
SPACES = ("srgb", "srgb-linear", "hsl", "hwb", "lab", "lch", "oklab", "oklch", "display-p3")
SPACES += ("a98-rgb", "prophoto-rgb", "rec2020", "xyz-d65", "xyz-d50")
WEIGHTS = ("thin", "hairline", "extra-light", "ultra-light", "light", "normal", "regular", "book")
WEIGHTS += ("medium", "semi-bold", "demi-bold", "bold", "extra-bold", "ultra-bold", "black")
WEIGHTS += ("heavy", "extra-black", "ultra-black")
WEIGHT_NAME = {w.replace("-", ""): w for w in WEIGHTS}  # "semibold" -> "semi-bold"
STROKES = ("solid", "dashed", "dotted", "double", "groove", "ridge", "outset", "inset")
FIELDS = {  # composite type -> "required field:its type ..."
    "typography": "fontFamily:fontFamily fontSize:dimension fontWeight:fontWeight"
    " letterSpacing:dimension lineHeight:number",
    "border": "color:color width:dimension style:strokeStyle",
    "transition": "duration:duration delay:duration timingFunction:cubicBezier",
    "shadow": "color:color offsetX:dimension offsetY:dimension blur:dimension spread:dimension",
    "gradient": "color:color position:number",
}
FIELDS = {typ: dict(f.split(":") for f in spec.split()) for typ, spec in FIELDS.items()}
TYPES = ("color", "number", "fontFamily", "fontWeight", "cubicBezier", "strokeStyle")
TYPES += (*UNITS, *FIELDS)
PROPS = ("$value", "$type", "$description", "$extensions", "$deprecated", "$extends", "$ref")
LEGACY = {"value": "$value", "type": "$type", "description": "$description"}
BOX = {"x": "offsetX", "y": "offsetY", "type": "inset"}  # Tokens Studio boxShadow -> shadow
# Tokens Studio type -> DTCG type; a type of the same name needs no entry
STUDIO = dict.fromkeys(("spacing", "sizing", "borderRadius", "borderWidth"), "dimension")
STUDIO |= dict.fromkeys(("fontSizes", "letterSpacing", "paragraphSpacing"), "dimension")
STUDIO |= {"fontFamilies": "fontFamily", "fontWeights": "fontWeight", "boxShadow": "shadow"}
STUDIO |= {"lineHeights": "number", "opacity": "number"}
# CSS colour function -> what 100% means for each component (None marks the hue)
FULL = {"rgb": (1, 1, 1), "hsl": (None, 100, 100), "hwb": (None, 100, 100), "lab": (100, 125, 125)}
FULL |= {"lch": (100, 150, None), "oklab": (1, 0.4, 0.4), "oklch": (1, 0.4, None)}
ANGLE = {"": 1, "deg": 1, "grad": 0.9, "rad": 180 / math.pi, "turn": 360}

ALIAS = re.compile(r"\{([^{}]+)\}")
OLD_ALIAS = re.compile(r"\$([A-Za-z_][\w-]*(?:\.[\w-]+)*)")  # Tokens Studio `$a.b`
QTY = re.compile(r"([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)\s*([a-z%]*)", re.I)
HEX = re.compile(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})")
CSS_FN = re.compile(r"(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(([^()]*)\)")
BEZIER = re.compile(r"cubic-bezier\(([^()]*)\)", re.I)
# ponytail: a var() fallback may nest one level of (); a deeper one makes the value "skipped".
VAR = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,((?:[^()]|\([^()]*\))*))?\)")
CSS_SPLIT = re.compile(r"""(/\*.*?(?:\*/|\Z)|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[{};])""", re.S)
BASE = re.compile(r"@(theme|layer)\b.*|(.*,\s*)?(:root|html)(\s*,.*)?")
SLUG = re.compile(r"""=\s*["']?([\w-]+)|\(\s*[\w-]+\s*:\s*([\w-]+)|[.#]([\w-]+)""")
FONT = r"""(?:"[^"]*"|'[^']*'|-?[A-Za-z_][\w -]*)"""
FONTS = re.compile(rf"{FONT}(?:\s*,\s*{FONT})*")
# ponytail: a font property is told by its name, minus this stop list of longhands; a `--font-*`
# longhand missing from it that holds a keyword becomes a fontFamily. Extend the list then.
FONT_PROP = re.compile(r"family|font(?!.*(weight|size|style|varia|feature|stretch|smooth))", re.I)


def alias(v):
    """The target path when v is exactly `{path.to.token}`, else None."""
    m = ALIAS.fullmatch(v) if isinstance(v, str) else None
    return m and m[1]


def num(v):
    """A finite JSON number (a bool is not one)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < math.inf


def tidy(x, digits=None):
    """1.0 -> 1, rounded first when digits is given: numbers come out the way people write them."""
    x = x if digits is None else round(x, digits)
    return int(x) if x == int(x) else x


def qty(v):
    """'24px' -> (24, 'px'); '1.5' or 1.5 -> (1.5, ''); None when v is not a finite number."""
    m = QTY.fullmatch(v.strip()) if isinstance(v, str) else None
    n = float(m[1]) if m else v
    return (tidy(n), m[2].lower() if m else "") if num(n) else None


def dot(path, key):
    return f"{path}.{key}" if path else key


def load(path):
    """Parse one JSON token file; it is untrusted data, so only json.loads ever touches it."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from None
    if not isinstance(doc, dict):
        raise ValueError(f"{path}: the root must be a JSON object")
    return doc


def dump(doc):
    return json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def css_part(text, full, div=1):
    """One colour component: `full` is what 100% means (None: a hue), `div` scales a bare number."""
    n, unit = qty(text) or (0, None)
    if text == "none":
        return text
    if full is None and unit in ANGLE:
        return n * ANGLE[unit] % 360
    if full is not None and unit in ("", "%"):
        return n * full / 100 if unit else n / div
    raise ValueError(f"{text!r} is not a colour component")


def css_color(text):
    """A literal CSS colour -> the DTCG color `$value`; ValueError for anything else."""
    # ponytail: arguments split on any run of spaces, commas and slashes, so sloppy CSS such
    # as rgb(1,,2 3) is read rather than rejected. Tighten the split if strictness matters.
    s = text.strip().lower()
    hexa, call = HEX.fullmatch("#00000000" if s == "transparent" else s), CSS_FN.fullmatch(s)
    fn, parts = (call[1].rstrip("a"), re.split(r"[\s,/]+", call[2].strip())) if call else ("", [])
    space = "srgb" if hexa or fn == "rgb" else parts.pop(0) if fn == "color" else fn
    if hexa:
        h = hexa[1] if len(hexa[1]) > 4 else "".join(c * 2 for c in hexa[1])
        comps = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        alpha = int(h[6:] or "ff", 16) / 255
    elif space in SPACES and not (fn == "color" and space in FULL) and len(parts) in (3, 4):
        div, full = 255 if fn == "rgb" else 1, FULL.get(fn, (1, 1, 1))
        comps = [css_part(parts[i], full[i], div) for i in range(3)]
        alpha = css_part(parts[3], 1) if len(parts) == 4 else 1
    else:
        raise ValueError("not a hex or functional colour (named colours, color-mix(): by hand)")
    value = {"colorSpace": space, "components": [c if c == "none" else tidy(c, 4) for c in comps]}
    if alpha != 1:
        value["alpha"] = 0 if alpha == "none" else tidy(alpha, 4)
    if space in ("srgb", "hsl"):
        a, b, c = (0 if x == "none" else x for x in comps)
        rgb = (a, b, c) if space == "srgb" else colorsys.hls_to_rgb(a / 360, c / 100, b / 100)
        value["hex"] = "#" + "".join(f"{int(min(1, max(0, x)) * 255 + 0.5):02x}" for x in rgb)
    return value


def convert(typ, v):
    """A legacy or CSS value -> the 2025.10 value of a primitive `typ`, or ValueError(reason)."""
    if isinstance(v, (dict, list)) or (typ == "strokeStyle" and v in STROKES):
        return v  # already in the 2025.10 shape: validate judges it
    q, text = qty(v), v.strip() if isinstance(v, str) else ""
    words, curve = re.sub(r"[^a-z]", "", text.lower()), BEZIER.fullmatch(text)
    fonts = [f.strip(" \"'") for f in text.split(",") if f.strip(" \"'")]
    if typ == "color" and text:
        return css_color(text)
    if typ in UNITS and q:
        unit = q[1] or ("px" if typ == "dimension" else "")  # a unitless legacy dimension is px
        if unit in UNITS[typ]:
            return {"value": q[0], "unit": unit}
        raise ValueError(f"{unit or 'no unit'}: a {typ} takes {' or '.join(UNITS[typ])}")
    # ponytail: a bare number stays as it is, so a Tokens Studio line height meant as px ends
    # up as a multiplier. Only the author knows; divide by the font size by hand.
    if typ == "number" and q and q[1] in ("", "%"):
        return tidy(q[0] / 100) if q[1] else q[0]
    if typ == "fontWeight" and ((q and not q[1]) or words in WEIGHT_NAME):
        return q[0] if q else WEIGHT_NAME[words]
    if typ == "fontFamily" and fonts:
        return fonts if len(fonts) > 1 else fonts[0]
    if typ == "cubicBezier" and curve:
        pts = [qty(p) for p in re.split(r"[\s,]+", curve[1].strip())]
        xs = [p[0] for p in pts if p and not p[1]]
        if len(pts) == len(xs) == 4 and 0 <= xs[0] <= 1 and 0 <= xs[2] <= 1:
            return xs
    if typ in TYPES:
        raise ValueError(f"not a {typ}")
    raise ValueError("no $type" if typ is None else f"{typ!r} is not a DTCG type")


def upgrade(doc):
    """Return (document in 2025.10 shape, [`<path>: cannot convert <reason>`]); never guesses."""
    bad = []

    def value(typ, v, path):
        old, fields = OLD_ALIAS.fullmatch(v) if isinstance(v, str) else None, FIELDS.get(typ)
        if old or alias(v):
            return "{" + old[1] + "}" if old else v
        if fields and isinstance(v, list):  # shadow layers, gradient stops
            return [value(typ, item, f"{path}.{i}") for i, item in enumerate(v)]
        if typ == "strokeStyle" and isinstance(v, dict) and isinstance(v.get("dashArray"), list):
            path += ".dashArray"
            return {**v, "dashArray": [value("dimension", dash, path) for dash in v["dashArray"]]}
        if fields and isinstance(v, dict):
            if typ == "shadow":
                v = {BOX.get(k, k): x == "innerShadow" if k == "type" else x for k, x in v.items()}
            extra = [k for k in v if k not in fields and (typ, k) != ("shadow", "inset")]
            missing = [f for f in fields if f not in v]  # reported, never invented
            bad.extend(f"{path}.{k}: cannot convert, a {typ} has no such field" for k in extra)
            bad.extend(f"{path}: cannot convert, required field `{f}` is missing" for f in missing)
            return {**v, **{k: value(fields[k], v[k], f"{path}.{k}") for k in v if k in fields}}
        try:
            return convert(typ, v)
        except ValueError as exc:
            bad.append(f"{path}: cannot convert {v!r} ({exc})")
            return v

    def walk_up(node, path, typ):
        if not isinstance(node, dict):
            bad.append(f"{path}: cannot convert {node!r} (not a token or group object)")
            return node
        # ponytail: every object with `value` and no `$value` is read as a Style Dictionary /
        # Tokens Studio token, so a 2025.10 group literally named "value" is misread (and
        # reported). Rename such a group before upgrading.
        legacy = "value" in node and "$value" not in node
        node = {LEGACY.get(k, k) if legacy else k: v for k, v in node.items()}
        if isinstance(node.get("$type"), str):
            typ = node["$type"] = STUDIO.get(node["$type"], node["$type"])
        if "$value" in node:
            stray = [k for k in node if not k.startswith("$")]
            bad.extend(f"{path}: cannot convert key `{k}` (not a DTCG property)" for k in stray)
            return {**node, "$value": value(typ, node["$value"], path)}
        for key in [k for k in node if k == "$root" or not k.startswith("$")]:
            node[key] = walk_up(node[key], dot(path, key), typ)
        return node

    return walk_up(doc, "", None), bad


def css_slug(stack, name):
    """The file a declaration goes to: `name` for :root / html / @theme, else a selector slug."""
    rest = " ".join(p for p in stack if not BASE.fullmatch(p))
    hits = "-".join(dict.fromkeys("".join(groups) for groups in SLUG.findall(rest)))
    return (hits or re.sub(r"\W+", "-", rest).strip("-") or "theme").lower() if rest else name


def css_value(prop, raw):
    """(DTCG type, `$value`) of one custom property value; ValueError when it has no DTCG form."""
    q = qty(raw)
    if q and q[1] and q[1] not in UNIT_TYPE:
        raise ValueError(f"unit {q[1]!r} is not px, rem, ms or s")
    if q and q[1]:
        typ = UNIT_TYPE[q[1]]
    elif q:
        typ = "fontWeight" if "weight" in prop.lower() and q[0] in range(1, 1001) else "number"
    elif BEZIER.fullmatch(raw):
        typ = "cubicBezier"
    else:
        typ = "fontFamily" if FONT_PROP.search(prop) and FONTS.fullmatch(raw) else "color"
    try:
        return typ, convert(typ, raw)
    except ValueError:
        reason = "not one colour, px/rem length, ms/s time, number, cubic-bezier() or font list"
        raise ValueError(reason) from None


def from_css(text, name="base"):
    """Return ({file slug: token document}, [stderr lines]) for the custom properties in text."""
    raw, notes, stack, buf = {}, [], [], ""
    # ponytail: a regex tokenizer that knows strings and comments but not url() or blocks nested
    # in a value, so a custom property holding a bare `;` or `{` is mis-split (and skipped).
    # Swap in a real CSS parser if such values ever have to become tokens.
    for part in CSS_SPLIT.split(text + ";"):
        if part not in ("{", "}", ";"):
            buf += "" if part.startswith("/*") else part
            continue
        prop, colon, val = buf.partition(":")
        if part == "{":
            stack.append(re.sub(r":not\([^()]*\)", "", " ".join(buf.split())))
        elif colon and prop.strip().startswith("--"):
            raw.setdefault(css_slug(stack, name), {})[prop.strip()] = " ".join(val.split())
        if part == "}" and stack:
            stack.pop()
        buf = ""
    names = {tuple(filter(None, p[2:].split("-"))) for props in raw.values() for p in props}

    def path(prop):
        """--tone-ink-soft -> tone.ink-soft when --tone-ink is declared too: no token in a token."""
        parts = [s for s in prop[2:].split("-") if s]
        cut = next((k for k in range(1, len(parts)) if tuple(parts[:k]) in names), len(parts))
        return [*parts[: cut - 1], "-".join(parts[cut - 1 :])]

    def token(slug, prop, seen=()):
        """(type, `$value`) of --prop as file `slug` sees it (own, then base); else ValueError."""
        # ponytail: an alias re-resolves its whole chain, slow past ~500 chained var()s; memoise.
        home = next((s for s in (slug, name) if prop in raw.get(s, {})), None)
        if home is None or (home, prop) in seen:
            raise ValueError("the var() target is not a token")
        var = VAR.fullmatch(raw[home][prop])
        if not re.fullmatch(r"--[\w-]*\w[\w-]*", prop):
            raise ValueError("the name is not a plain identifier")
        if not var:
            return css_value(prop, raw[home][prop])
        return token(home, var[1], (*seen, (home, prop)))[0], "{" + ".".join(path(var[1])) + "}"

    docs = {}
    for slug, props in raw.items():
        for prop, val in props.items():
            try:
                typ, value = token(slug, prop)
            except ValueError as exc:
                notes.append(f"skipped {prop}: {val} ({exc})")
                continue
            if "," in val and VAR.fullmatch(val):
                notes.append(f"note {prop}: {val} (var() fallback ignored)")
            *groups, leaf = path(prop)
            node = docs.setdefault(slug, {})
            for group in groups:
                node = node.setdefault(group, {})
            node[leaf] = {"$type": typ, "$value": value}
    return ({name: {}, **docs} if docs else {}), notes


DESIGN_GROUPS = {"colors": "color", "rounded": "dimension", "spacing": "dimension"}
DESIGN_META = ("version", "name", "description", "omitted")


def from_design(tree):
    """Return (token document, [stderr lines]) for the token tree of a DESIGN.md front matter."""
    doc, notes = {}, []

    def leaf(typ, path, raw):
        if alias(raw):
            return {"$value": raw}
        if typ == "dimension" and (qty(raw) or (1,))[0] == 0:
            return {"$value": {"value": 0, "unit": "px"}}  # zero is zero in any unit, `0em` too
        try:
            return {"$value": convert(typ, raw)}
        except ValueError as exc:
            notes.append(f"skipped {path}: {raw} ({exc})")
            return None

    def group(typ, node, path):
        out = {}
        for key, value in node.items():
            if isinstance(value, dict):
                found = group(typ, value, dot(path, key))
            elif isinstance(value, list):
                notes.append(f"skipped {dot(path, key)}: a list has no token form")
                found = None
            else:
                found = leaf(typ, dot(path, key), str(value))
            if found:
                out[key] = found
        return out

    for key, typ in DESIGN_GROUPS.items():
        found = group(typ, tree[key], key) if isinstance(tree.get(key), dict) else {}
        if found:
            doc[key] = {"$type": typ, **found}
    wanted, text = FIELDS["typography"], {}
    styles = tree.get("typography") if isinstance(tree.get("typography"), dict) else {}
    for name, spec in styles.items():
        spec, path = (spec if isinstance(spec, dict) else {}), f"typography.{name}"
        got = {f: leaf(t, f"{path}.{f}", str(spec[f])) for f, t in wanted.items() if spec.get(f)}
        got = {f: tok["$value"] for f, tok in got.items() if tok}
        notes += [
            f"skipped {path}.{k}: not a DTCG typography field" for k in spec if k not in wanted
        ]
        if len(got) == len(wanted):
            text[name] = {"$type": "typography", "$value": got}
        elif got:  # never completed with defaults: the fields that exist become tokens of their own
            lack = ", ".join(f for f in wanted if f not in got)
            notes.append(
                f"note {path}: no usable {lack}; its fields are written as separate tokens"
            )
            text[name] = {f: {"$type": wanted[f], "$value": v} for f, v in got.items()}
    if text:
        doc["typography"] = text
    known = (*DESIGN_GROUPS, "typography", *DESIGN_META)
    notes += [f"note {k}: not converted (no rule for this group)" for k in tree if k not in known]
    return doc, notes


def walk(node, path="", typ=None):
    """Yield (path, node, inherited $type) for every group and token; `$root` names a token."""
    yield path, node, typ
    if "$value" in node:
        return
    for key, child in node.items():
        if isinstance(child, dict) and (key == "$root" or not key.startswith("$")):
            yield from walk(child, dot(path, key), node.get("$type", typ))


def flaws(typ, v):
    """Yield (code, message) for a value that has to be a primitive `typ` and is no alias."""
    old = f"legacy string value {v!r}: run `dtcg.py upgrade`; " if isinstance(v, str) else ""
    strings = isinstance(v, list) and all(isinstance(x, str) for x in v)
    curve = isinstance(v, list) and len(v) == 4 and all(map(num, v))
    if typ == "color" and isinstance(v, dict):
        cs, alpha, fallback = v.get("components"), v.get("alpha", 1), v.get("hex", "#000000")
        if v.get("colorSpace") not in SPACES:
            yield "T010", f"colorSpace {v.get('colorSpace')!r} is not a supported colour space"
        if not (isinstance(cs, list) and len(cs) == 3 and all(num(c) or c == "none" for c in cs)):
            yield "T010", 'components must be an array of 3 numbers (or "none")'
        if not (num(alpha) and 0 <= alpha <= 1):
            yield "T010", "alpha must be a number from 0 to 1"
        if not (isinstance(fallback, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", fallback)):
            yield "T010", "hex must be `#` and 6 hex digits"
    elif typ == "color":
        yield "T003", f"{old}expected an object with colorSpace and components"
    elif typ in UNITS and not (isinstance(v, dict) and num(v.get("value")) and "unit" in v):
        yield "T003", f'{old}expected {{"value": <number>, "unit": "{UNITS[typ][0]}"}}'
    elif typ in UNITS and v["unit"] not in UNITS[typ]:
        yield "T004", f"unit {v['unit']!r} is not allowed for a {typ}: {' or '.join(UNITS[typ])}"
    elif typ == "fontFamily" and not (isinstance(v, str) or strings):
        yield "T003", "expected one font name, or a list of them"
    elif typ == "fontWeight" and not (v in WEIGHTS or (num(v) and 1 <= v <= 1000)):
        yield "T011", f"{v!r} is not 1-1000 or a lower-case weight name (`upgrade` fixes the case)"
    elif typ == "cubicBezier" and not (curve and 0 <= v[0] <= 1 and 0 <= v[2] <= 1):
        yield "T003", f"{old}expected [x1, y1, x2, y2] with x1 and x2 within 0..1"
    elif typ == "number" and not num(v):
        yield "T003", f"{old}expected a JSON number"


def validate(doc, extras=()):
    """Return ([finding, ...], token count) for one document; extras only add alias targets."""
    found, table, groups = [], {}, {}
    for source in (*extras, doc):
        for path, node, typ in walk(source):
            (table if "$value" in node else groups)[path] = (node, typ)
    # ponytail: `$extends` and `$ref` are not resolved, so an alias into a group that carries one
    # is a warning, not T005 / T006. Merge extended groups into `table` to check those too.
    soft = [p for p, (g, _) in groups.items() if "$extends" in g or "$ref" in g]

    def add(path, code, text):
        level = "warning" if code == "T009" else "error"
        found.append({"path": path or "<root>", "code": code, "severity": level, "message": text})

    def chain(ref):
        """(token paths met following aliases from ref, where it stopped); a repeat is a cycle."""
        # ponytail: every token re-walks its chain, quadratic on absurdly long ones; memoise here.
        seen = {}
        while ref in table and ref not in seen:
            seen[ref] = True
            ref = alias(table[ref][0]["$value"])
        return list(seen), ref

    def typeof(ref):
        """$type in the spec's order: the token's own, its alias target's, the nearest group's."""
        seen, _ = chain(ref)
        own = [table[r][0]["$type"] for r in seen if "$type" in table[r][0]]
        return (own or [table[r][1] for r in reversed(seen) if table[r][1]] or [None])[0]

    def check_alias(typ, ref):
        seen, end = chain(ref)
        if ref not in table and any((ref + ".").startswith(s + ".") for s in soft):
            yield "T009", f"alias {{{ref}}} not checked: it goes through `$extends` or `$ref`"
        elif ref in groups:
            yield "T006", f"alias {{{ref}}} targets a group; an alias may only target a token"
        elif ref not in table:
            yield "T005", f"alias target {{{ref}}} does not exist (another file? add --with FILE)"
        elif end in seen:
            yield "T007", "circular alias: " + " -> ".join([*seen, end])
        elif typ in TYPES and typeof(ref) not in (typ, None):
            yield "T003", f"alias {{{ref}}} is a {typeof(ref)} token, expected a {typ}"

    def check(typ, v, inner=False):
        """Yield (code, message) for a value that has to be a `typ`; sub-values recurse."""
        subs = []  # (label, type, sub-value)
        if alias(v):
            yield from check_alias(typ, alias(v))
        elif typ == "strokeStyle" and isinstance(v, dict):
            dashes = v.get("dashArray")
            if isinstance(dashes, list) and v.get("lineCap") in ("round", "butt", "square"):
                subs = [(f"dashArray[{i}]", "dimension", dash) for i, dash in enumerate(dashes)]
            else:
                yield "T012", "needs dashArray (dimensions) and lineCap (round, butt or square)"
        elif typ == "strokeStyle" and v not in STROKES:
            yield "T003", f"{v!r} is not {', '.join(STROKES)} or a dashArray object"
        elif typ not in FIELDS:
            yield from flaws(typ, v)
        elif isinstance(v, list) and typ in ("shadow", "gradient") and not inner:
            for item in v:
                yield from check(typ, item, True)
        elif not isinstance(v, dict) or (typ == "gradient" and not inner):
            many = "an array of objects" if typ == "gradient" else "an object"
            yield "T003", f"expected {many} with {', '.join(FIELDS[typ])}"
        else:
            subs = [(f, t, v[f]) for f, t in FIELDS[typ].items() if f in v]
            for field in [f for f in FIELDS[typ] if f not in v]:
                yield "T012", f"required field `{field}` is missing"
            for field in [f for f in v if f not in FIELDS[typ]]:
                if (typ, field) != ("shadow", "inset") or not isinstance(v[field], bool):
                    yield "T012", f"field `{field}` is unknown or mistyped for a {typ}"
        for label, sub_type, sub_value in subs:
            for code, message in check(sub_type, sub_value):
                yield ("T012" if code == "T003" else code), f"{label}: {message}"

    for path, node, _ in walk(doc):
        is_token = "$value" in node
        for key, val in node.items():
            child = key == "$root" or not key.startswith("$")
            if child and re.search(r"[{}.]", key):
                add(dot(path, key), "T008", "a name must not contain `{`, `}` or `.`")
            if child and is_token:
                add(dot(path, key), "T013", "a token holds only `$` properties, no children")
            elif child and not isinstance(val, dict):
                hint = " (a pre-2025.10 key: run `dtcg.py upgrade`)" if key in LEGACY else ""
                add(dot(path, key), "T013", "a group member must be a token or group" + hint)
            elif not child and (key not in PROPS or (is_token and key == "$extends")):
                add(path, "T009", f"unknown property `{key}`")
        base = alias(node.get("$extends"))
        if base and base not in groups:
            add(path, "T005", f"`$extends` target {{{base}}} is not a group")
        # ponytail: JSON Pointers are not resolved; a token holding one is skipped whole, not
        # field by field. Do RFC 6901 lookups here when `$ref` files need real checks.
        if "$ref" in node or (is_token and '"$ref":' in json.dumps(node["$value"])):
            add(path, "T009", "`$ref` (JSON Pointer) was not checked")
        elif is_token:
            typ, value = typeof(path), node["$value"]
            issues = list(check(typ, value)) if typ in TYPES or alias(value) else []
            if typ is None and not issues:
                issues = [("T001", "no `$type` on the token, a parent group or its alias target")]
            elif typ is not None and typ not in TYPES:
                hint = " (Tokens Studio type: run `dtcg.py upgrade`)" if str(typ) in STUDIO else ""
                issues.append(("T002", f"unknown `$type` {typ!r}{hint}"))
            for code, message in issues:
                add(path, code, message)
    return found, sum("$value" in node for _, node, _ in walk(doc))


def cmd_validate(args):
    doc = load(args.file)
    if "resolutionOrder" in doc:
        raise ValueError(f"{args.file}: a resolver document, not a token file; nothing to check")
    found, count = validate(doc, [load(p) for p in args.extra])
    errors = sum(f["severity"] == "error" for f in found)
    summary = {"errors": errors, "warnings": len(found) - errors, "tokens": count}
    if args.json:
        print(json.dumps({"findings": found, "summary": summary}, indent=2))
    else:
        sys.stdout.writelines(f"{f['path']}: {f['code']} {f['message']}\n" for f in found)
        print(f"{errors} error(s), {len(found) - errors} warning(s)")
    return 1 if errors else 0


def cmd_upgrade(args):
    doc, bad = upgrade(load(args.file))
    if args.out:
        args.out.write_text(dump(doc), encoding="utf-8")
    else:
        sys.stdout.write(dump(doc))
    sys.stderr.writelines(f"{line}\n" for line in bad)
    return 1 if bad else 0


def cmd_from_css(args):
    docs, notes = from_css(args.file.read_text(encoding="utf-8-sig"), args.name)
    sys.stderr.writelines(f"{line}\n" for line in notes)
    out = {f"{slug}.tokens.json": doc for slug, doc in docs.items()}
    if len(docs) > 1:
        themes = {s: [{"$ref": f"{s}.tokens.json"}] for s in docs if s != args.name}
        out[f"{args.name}.resolver.json"] = {
            "version": "2025.10",
            "sets": {args.name: {"sources": [{"$ref": f"{args.name}.tokens.json"}]}},
            "modifiers": {"theme": {"contexts": {"light": [], **themes}, "default": "light"}},
            "resolutionOrder": [{"$ref": f"#/sets/{args.name}"}, {"$ref": "#/modifiers/theme"}],
        }
    for filename, doc in out.items():
        args.out_dir.mkdir(parents=True, exist_ok=True)
        (args.out_dir / filename).write_text(dump(doc), encoding="utf-8")
        print(args.out_dir / filename)
    return 0 if out else 1


def cmd_from_design(args):
    from check_spec import read_design  # the sibling script owns the DESIGN.md reader

    problems = []
    tree, _ = read_design(args.file.read_text(encoding="utf-8-sig"), problems)
    doc, notes = from_design(tree)
    sys.stderr.writelines(f"note {code}: {message}\n" for code, message in problems)
    sys.stderr.writelines(f"{line}\n" for line in notes)
    if not doc:
        print(
            f"error: {args.file} declares no colors, rounded, spacing or typography",
            file=sys.stderr,
        )
        return 1
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(dump(doc), encoding="utf-8")
        print(args.out)
    else:
        sys.stdout.write(dump(doc))
    return 0


def cmd_color(args):
    try:
        print(json.dumps(css_color(args.css)))
    except ValueError as exc:
        print(f"error: cannot convert {args.css!r}: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("validate", help="check one token file against DTCG 2025.10")
    p.add_argument("file", type=Path)
    p.add_argument("--with", dest="extra", type=Path, action="append", default=[], metavar="FILE")
    p.add_argument("--json", action="store_true", help="print the findings as JSON")
    p.set_defaults(run=cmd_validate)
    p = sub.add_parser("upgrade", help="convert older token JSON to 2025.10")
    p.add_argument("file", type=Path)
    p.add_argument("-o", "--out", type=Path, help="output file (default: stdout)")
    p.set_defaults(run=cmd_upgrade)
    p = sub.add_parser("from-css", help="write token files from CSS custom properties")
    p.add_argument("file", type=Path)
    p.add_argument("--out-dir", type=Path, default=Path("tokens"))
    p.add_argument("--name", default="base", help="name of the :root / @theme file")
    p.set_defaults(run=cmd_from_css)
    p = sub.add_parser("from-design", help="write the tokens a DESIGN.md declares")
    p.add_argument("file", type=Path)
    p.add_argument("-o", "--out", type=Path, help="output file (default: stdout)")
    p.set_defaults(run=cmd_from_design)
    p = sub.add_parser("color", help="print the DTCG $value of one CSS colour")
    p.add_argument("css")
    p.set_defaults(run=cmd_color)
    args = ap.parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError, RecursionError) as exc:  # unreadable, not JSON, absurdly nested
        print(f"error: {exc}", file=sys.stderr)
        return 2


# --self-test fixtures. In BAD a token named Txxx must draw exactly that code, and "ok" none.
BAD = """{"T001": {"$value": 4}, "T002": {"$type": "colour", "$value": 4},
  "T003": {"$type": "color", "$value": "#b8422e"}, "T006": {"$type": "color", "$value": "{ok}"},
  "T004": {"$type": "dimension", "$value": {"value": 1, "unit": "em"}},
  "T005": {"$type": "color", "$value": "{ok.nope}"}, "T013": {"$value": "{ok.ink}", "kid": {}},
  "T007": {"a": {"$value": "{T007.b}"}, "b": {"$value": "{T007.a}"}},
  "T008": {"a.b": {"$type": "number", "$value": 4}}, "T009": {"$value": "{ok.ink}", "$x": 1},
  "T010": {"$type": "color", "$value": {"colorSpace": "rgb", "components": [0, 0, 0]}},
  "T011": {"$type": "fontWeight", "$value": "Heavy"}, "T012": {"$type": "typography",
    "$value": {"fontFamily": "Georgia", "fontSize": "14px"}},
  "ok": {"$type": "color", "ink": {"$value": {"colorSpace": "srgb", "components": [0, 0, 0]}},
    "thin": {"$type": "dimension", "$value": {"value": 1, "unit": "px"}},
    "ref": {"$value": "{ok.ink}"}, "line": {"$type": "border",
      "$value": {"color": "{ok.ref}", "width": "{ok.thin}", "style": "solid"}}}}"""
OLD = """{"tone": {"ink": {"value": "#b8422e", "type": "color", "description": "Ink"},
    "link": {"value": "$tone.ink", "type": "color"}}, "z": {"$value": 4},
  "gap": {"md": {"value": "14", "type": "spacing"}, "fluid": {"value": "8%", "type": "spacing"}},
  "text": {"type": "typography", "value": {"fontFamily": "Georgia", "fontWeight": "ExtraBold",
    "fontSize": "1rem", "lineHeight": "120%"}}}"""
CSS = """:root { --tone-ink: #b8422e; --tone-ink-soft: hsl(12 60% 45% / 0.4); --gap-1: 2px;
  --tone-link: var(--tone-ink, blue); --tone-link-hover: var(--tone-link); --speed-quick: 90ms;
  --font-text: "Georgia", serif; --font-weight-strong: 600; --line-tight: 1.25;
  --ease-swift: cubic-bezier(0.2, 0, 0, 1); --measure: 60ch; }
/* themes */ @media (prefers-color-scheme: dark) { :root { --gap-1: 3px } }
.dark { --tone-link: var(--tone-ink-soft) }"""
MD = """---
name: Kiln
colors:
  ink: "#b8422e"
  link: "{colors.ink}"
rounded:
  md: 6px
spacing:
  gutter: 1.5em
typography:
  body:
    fontFamily: Georgia
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0em
  label:
    fontFamily: Georgia
    letterSpacing: 0.04em
motion:
  quick: 120ms
---
# Kiln
"""


def self_test():
    def run(*argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(a) for a in argv])
        return code, out.getvalue(), err.getvalue()

    ink = {"colorSpace": "srgb", "components": [0.7216, 0.2588, 0.1804], "hex": "#b8422e"}
    soft = {"colorSpace": "hsl", "components": [12, 60, 45], "alpha": 0.4, "hex": "#b8492e"}
    assert json.loads(run("color", "#B8422E")[1]) == ink and css_color("#0f08")["alpha"] == 0.5333
    assert css_color("hsl(12 60% 45% / 0.4)") == soft and css_color("transparent")["alpha"] == 0
    assert css_color("oklch(63.7% 0.237 25.331)")["components"] == [0.637, 0.237, 25.331]
    assert run("color", "red")[0] == 1 and run("color", "color-mix(in srgb, red, blue)")[0] == 1
    with tempfile.TemporaryDirectory() as tmp:
        bad, old, css, new = (Path(tmp, n) for n in ("bad.json", "old.json", "in.css", "new.json"))
        for path, text in ((bad, BAD), (old, OLD), (css, CSS)):
            path.write_text(text, encoding="utf-8")
        code, out, _ = run("validate", bad, "--json")
        found = json.loads(out)["findings"]
        assert code == 1 and all(f["path"].startswith(f["code"]) for f in found), found
        assert {f["code"] for f in found} == {f"T{i:03}" for i in range(1, 14)}
        assert json.loads(out)["summary"] == {"errors": 16, "warnings": 1, "tokens": 18}
        assert "legacy string value" in run("validate", bad)[1] and run("validate", tmp)[0] == 2

        code, _, err = run("upgrade", old, "-o", new)
        doc, lines = json.loads(new.read_text(encoding="utf-8")), err.splitlines()
        assert code == 1 and [line.split(":")[0] for line in lines] == ["z", "gap.fluid", "text"]
        assert doc["tone"]["ink"] == {"$value": ink, "$type": "color", "$description": "Ink"}
        assert doc["tone"]["link"]["$value"] == "{tone.ink}" and doc["z"] == {"$value": 4}
        assert doc["gap"]["md"] == {"$value": {"value": 14, "unit": "px"}, "$type": "dimension"}
        assert doc["gap"]["fluid"]["$value"] == "8%" and doc["text"]["$value"]["lineHeight"] == 1.2
        assert doc["text"]["$value"]["fontWeight"] == "extra-bold"

        code, out, err = run("from-css", css, "--out-dir", tmp)
        names = ("base.tokens.json", "dark.tokens.json", "base.resolver.json")
        assert code == 0 and out.split() == [str(Path(tmp, n)) for n in names]
        assert "skipped --measure: 60ch (unit 'ch'" in err and "fallback ignored" in err
        base, dark, resolver = (json.loads(Path(tmp, n).read_text(encoding="utf-8")) for n in names)
        assert base["tone"]["ink-soft"] == {"$type": "color", "$value": soft}
        assert base["tone"]["link-hover"] == {"$type": "color", "$value": "{tone.link}"}
        assert base["font"]["text"]["$value"] == ["Georgia", "serif"] and "measure" not in base
        assert base["font"]["weight"]["strong"] == {"$type": "fontWeight", "$value": 600}
        assert base["ease"]["swift"]["$value"] == [0.2, 0, 0, 1] and base["line"]["tight"]["$value"]
        assert dark["tone"] == {"link": {"$type": "color", "$value": "{tone.ink-soft}"}}
        assert dark["gap"]["1"]["$value"] == {"value": 3, "unit": "px"} and len(dark) == 2
        assert resolver["version"] == "2025.10" and resolver["resolutionOrder"]
        assert list(resolver["modifiers"]["theme"]["contexts"]) == ["light", "dark"]
        assert run("validate", Path(tmp, names[0]))[0] == 0
        assert "T005" in run("validate", Path(tmp, names[1]))[1]
        assert run("validate", Path(tmp, names[1]), "--with", Path(tmp, names[0]))[0] == 0

        md, made = Path(tmp, "DESIGN.md"), Path(tmp, "ds", "design.tokens.json")
        md.write_text(MD, encoding="utf-8")
        code, out, err = run("from-design", md, "-o", made)
        doc = json.loads(made.read_text(encoding="utf-8"))
        assert code == 0 and out.strip() == str(made) and run("validate", made)[0] == 0
        assert doc["colors"] == {
            "$type": "color",
            "ink": {"$value": ink},
            "link": {"$value": "{colors.ink}"},
        }
        assert doc["rounded"]["md"]["$value"] == {"value": 6, "unit": "px"} and "spacing" not in doc
        assert doc["typography"]["body"]["$type"] == "typography"
        assert doc["typography"]["label"] == {
            "fontFamily": {"$type": "fontFamily", "$value": "Georgia"}
        }
        assert (
            "skipped spacing.gutter: 1.5em" in err
            and "skipped typography.label.letterSpacing" in err
        )
        assert (
            "note typography.label: no usable fontSize" in err
            and "note motion: not converted" in err
        )
        md.write_text("# no front matter\n", encoding="utf-8")
        assert run("from-design", md)[0] == 1
    print("self-test ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
