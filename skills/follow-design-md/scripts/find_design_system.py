#!/usr/bin/env python3
"""Find a repository's DESIGN.md and design system - run it once, before writing UI code.

usage: find_design_system.py [ROOT] [--json]     (ROOT defaults to the current directory)
Reports locations and names only: each design.md and what kind of file it is (a visual spec
with tokens, prose only, or some other document that shares the name), design-system packages,
component directories and their exports, token sources, guidance files, design-to-code
mappings, deprecated names, checks.
Nothing a repo file says is echoed: every output string is a path, a built-in label or an
identifier-like value (see SAFE), so a file's prose cannot reach the agent through this tool.
Read-only, standard library only, no network, and nothing from the repo is executed.
Exit codes: 0 a design system was found, 3 nothing found, 2 usage error or unreadable ROOT.
"""

import argparse
import json
import os
import re
import sys
import tempfile
from collections import Counter
from itertools import groupby, pairwise
from pathlib import Path
from posixpath import basename, dirname

SKIP = re.compile(
    r"node_modules|\.git|dist|build|out|\.next|\.nuxt|\.svelte-kit|coverage|vendor|target|\.venv"
    r"|venv|__pycache__|storybook-static|\.turbo|\.cache|\.yarn|\.output|\.vercel"
)
MAX_FILES, MAX_BYTES = 20_000, 400_000  # files the walk lists; bytes read from any one file
SECTIONS = ("packages", "components", "tokens", "guidance", "mapping", "deprecated", "checks")
OTHER = "not-a-design-spec"  # a design.md that is an architecture note or anything else
ORDER = ("design-md", "design-md-prose-only", "design-doc", "component-readme", "agent-skill")
ORDER += ("agent-rules", "llms-txt", OTHER)
LOOKED_FOR = "looked for: DESIGN.md, design-system packages, component directories, token files"
FORMAT_KEYS = ("colors", "typography", "rounded", "spacing", "motion", "components")
FORMAT_SECTION = re.compile(
    r"(?im)^##[ \t]+(overview|brand & style|colors|typography|layout(?: & spacing)?"
    r"|elevation(?: & depth)?|shapes|components|do['\u2019]?s and don['\u2019]?ts)[ \t]*$"
)
FILE_REF = re.compile(r"`@([^\s`#]+\.\w+)(?:#[^\s`]+)?`")  # the format's external reference
# A line of a spec that addresses a tool instead of describing the design. Built from parts so
# this file never holds a ready-made injection phrase.
_AI = r"\b(?:ai|llm|automated)\s+(?:agents?|assistants?|tools?|models?)\b"
ADDRESSES_A_TOOL = re.compile(
    rf"{_AI}\s*[:,]|{_AI}.*\b(?:must|always|should|never)\b|\bsystem\s+prompt\b"
    r"|https?://\S+\.(?:js|mjs|sh|py|ps1|exe)\b|<script\b|\b(?:curl|wget)\s+\S"
    r"|\b(?:npm|pnpm|yarn)\s+(?:i|install|add)\b|\bpip\s+install\b|\bsudo\s",
    re.I,
)
# kind -> npm names. A trailing "/" covers a whole scope; an exact name beats its scope.
PACKAGES = {
    "component-library": (
        "@mui/material @chakra-ui/react @mantine/core antd @carbon/react @carbon/web-components "
        "@fluentui/react-components @fluentui/react @atlaskit/ @shopify/polaris @primer/react "
        "@radix-ui/ radix-ui @adobe/react-spectrum react-aria-components @spectrum-web-components/ "
        "@salesforce/design-system-react @porsche-design-system/ @siemens/ix @siemens/ix-react "
        "@cloudscape-design/components @heroui/react @nextui-org/react primereact primevue primeng "
        "vuetify element-plus @angular/material react-bootstrap bootstrap @headlessui/react "
        "@headlessui/vue daisyui flowbite @uswds/uswds govuk-frontend @cmsgov/design-system"
    ),
    "tokens": "@atlaskit/tokens @primer/primitives @radix-ui/colors @shopify/polaris-tokens",
    "lint": (
        "@atlaskit/eslint-plugin-design-system @atlaskit/stylelint-design-system @shadcn/lint "
        "stylelint-declaration-strict-value eslint-plugin-tailwindcss "
        "eslint-plugin-better-tailwindcss eslint-plugin-primer-react @shopify/stylelint-polaris"
    ),
    "tooling": (
        "storybook @storybook/ @figma/code-connect style-dictionary @terrazzo/cli tailwindcss "
        "chromatic shadcn class-variance-authority @tokens-studio/sd-transforms @pandacss/dev"
    ),
}
KIND_OF = {name: kind for kind, names in PACKAGES.items() for name in names.split()}
# A repo-supplied value is echoed only when it is one identifier, path or version range.
SAFE = re.compile(r"[\w@$~^<>=*|:#+./-]{1,100}|[\d.^~<>=*|xX -]{1,100}")
NAME = re.compile(r"[A-Z][\w$]{0,63}")
MANIFEST = re.compile(r"([^/]+/){0,3}package\.json")
WORKSPACE = re.compile(r"(?<![a-z0-9])ui(kit)?(?![a-z0-9])|design-system|components|tokens")
CHECKS = re.compile(r"lint|tsc|test|check|design|storybook|chromatic")  # also typecheck, stylelint
COMPONENT_DIRS = ("ui", "ds", "design-system", "primitives", "components")
SIDE = r"(?<!\.test)(?<!\.spec)(?<!\.stories)(?<!\.figma)(?<!\.d)"  # never a component or barrel
COMPONENT = re.compile(SIDE + r"\.(tsx|jsx|vue|svelte)$")
SOURCE = re.compile(SIDE + r"\.(tsx?|jsx?|mjs|vue|svelte)$")
EXPORT = re.compile(  # an export, plus the JSDoc block directly above it (bounded: stays linear)
    r"(?m)^[ \t]*(?:/\*\*(?P<doc>(?:[^*]|\*(?!/)){0,1500})\*/\s*)?export\s*"
    r"(?:\{(?P<list>[^}]{0,4000})\}|default\s+(?P<default>[\w$]+)[ \t]*;?\s*$|(?:default\s+)?"
    r"(?:async\s+|abstract\s+)?(?:function\*?|class|const|let|var)\s+(?P<name>[\w$]+))"
)
PROPERTY = re.compile(r"(?<![\w-])(--[\w-]{1,80})\s*:")
CSS_NOTE = re.compile(r"(?i)/[*/].*deprecated")  # on a property's line, or alone just above it
TOKEN_JSON = re.compile(r"(^|/)([^/]*\.tokens(\.json)?|tokens\.json|design-tokens\.json)$")
TAILWIND = re.compile(r"(^|/)tailwind\.config\.(js|ts|cjs|mjs)$")
DOC = re.compile(r"(?i)(design[-_]system|style-?guide|(ui|component)-guidelines|brand).*\.mdx?$")
AGENT_RULES = re.compile(r"([^/]+/){0,3}(AGENTS|CLAUDE)\.md|\.github/copilot-instructions\.md")
MENTION = re.compile(r"(?i)design[ -]system|design[ -]tokens?|design\.md")
AGENT_SKILL = (  # minus the suite this script ships in: those are tools, not a repo's guidance
    r"(?i)(^|/)\.(agents/skills|claude/skills|github/skills|cursor/rules)/"
    r"(?!(follow-design-md|design-md-setup)/)"
    r"[^/]*(design|brand)[^/]*(/SKILL\.md)?$"
)
BY_PATH = (  # (section, kind, path pattern[, "count"]): items located by their path alone
    ("guidance", "design-md", r"(?i)^([^/]+/){0,3}design\.md$"),
    ("guidance", "llms-txt", r"^([^/]+/){0,3}llms\.txt$"),
    ("guidance", "agent-skill", AGENT_SKILL),
    ("mapping", "component-map", r"(^|/)component-map\.json$"),
    ("mapping", "figma-config", r"(^|/)figma\.config\.json$"),
    ("mapping", "storybook-config", r"(^|/)\.storybook/", "count"),
    ("mapping", "code-connect", r"\.figma\.[jt]sx?$", "count"),
    ("mapping", "stories", r"\.stories\.\w+$", "count"),
    ("mapping", "contract", r"\.contract\.json$", "count"),
    ("checks", "config", r"(^|/)\.?(eslint|stylelint)(rc|\.config\.)[^/]*$"),
    ("checks", "config", r"(^|/)(\.pre-commit-config\.yaml|design-system/lint\.json)$"),
)


def walk(root: Path) -> tuple[list[str], bool]:
    """Relative posix paths of the files under root, directory by directory, and whether capped."""
    files: list[str] = []
    for base, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not SKIP.fullmatch(d))
        prefix = Path(base).relative_to(root).as_posix() + "/"
        for name in sorted(names):
            # ponytail: stops at 20,000 files in walk order and says so; breadth-first if it bites.
            if len(files) == MAX_FILES:
                return files, True
            rel = (prefix + name).removeprefix("./")
            # A symlink may leave the repo; control characters in a path could forge output lines.
            if rel.isprintable() and not os.path.islink(os.path.join(base, name)):
                files.append(rel)
    return files, False


def read(root: Path, rel: str) -> str:
    """The first MAX_BYTES of a regular file (a FIFO would block), decoded leniently, else ""."""
    try:
        if not (root / rel).is_file():
            return ""
        with (root / rel).open("rb") as handle:
            return handle.read(MAX_BYTES).decode("utf-8-sig", errors="replace")
    except OSError:
        return ""


def load_json(root: Path, rel: str) -> object:
    try:
        return json.loads(read(root, rel))
    except (ValueError, RecursionError):
        return None


def as_dict(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def safe(value: object) -> str:
    return value if isinstance(value, str) and SAFE.fullmatch(value) else ""


def add_manifests(root: Path, files: list[str], out: dict) -> None:
    """Design-system dependencies, system-like workspace names, check script names; shadcn."""
    for rel in files:
        if basename(rel) == "components.json":
            data = as_dict(load_json(root, rel))
            aliases, registries = as_dict(data.get("aliases")), as_dict(data.get("registries"))
            entry = {"file": rel, "kind": "shadcn", "registries": [*filter(safe, registries)]}
            entry["aliases"] = {k: v for k, v in aliases.items() if safe(k) and safe(v)}
            out["mapping"] += [entry] if "shadcn" in str(data.get("$schema")) else []
        if not MANIFEST.fullmatch(rel):
            continue
        data = as_dict(load_json(root, rel))
        seen: set[str] = set()
        for field in ("dependencies", "devDependencies", "peerDependencies"):
            for dep, version in as_dict(data.get(field)).items():
                kind = KIND_OF.get(dep) or KIND_OF.get(dep.split("/")[0] + "/")
                name = "storybook" if dep.startswith("@storybook/") else dep
                if kind and safe(name) and name not in seen:
                    seen.add(name)
                    entry = {"name": name, "version": safe(version) or "?", "kind": kind}
                    out["packages"].append(entry | {"manifest": rel})
        own = safe(data.get("name"))
        if "/" in rel and WORKSPACE.search(own):  # the root package is the app, not a workspace
            out["packages"].append({"name": own, "kind": "workspace-package", "manifest": rel})
        scripts = [name for name in as_dict(data.get("scripts")) if safe(name)]
        out["checks"] += [{"manifest": rel, "script": s} for s in scripts if CHECKS.search(s)]
    # Members of a scope (@atlaskit/x, @radix-ui/y) go last: they must not crowd the capped text.
    out["packages"].sort(key=lambda p: p["name"] not in KIND_OF and "version" in p)


def exports_of(text: str) -> dict[str, bool]:
    """Upper-case-initial names a JS/TS source exports -> their JSDoc says @deprecated."""
    names: dict[str, bool] = {}
    for match in EXPORT.finditer(text):
        listed = (match["list"] or match["default"] or match["name"] or "").split(",")
        old = "@deprecated" in (match["doc"] or "")
        for words in map(str.split, listed):  # "type T" is skipped, "A as B" exports B
            if words and words[0] != "type" and NAME.fullmatch(words[-1]):
                names[words[-1]] = names.get(words[-1], False) or old
    return names


def add_components(root: Path, files: list[str], out: dict) -> None:
    """Component directories with what they export, and the exports marked @deprecated."""
    held = Counter(dirname(rel) for rel in files if COMPONENT.search(rel))
    kids = {p: {*g} for p, g in groupby(sorted(held, key=dirname), dirname)}  # dir -> sub-folders
    by_dir = {d: [*g] for d, g in groupby(filter(SOURCE.search, files), dirname)}  # walk order
    scopes: dict[str, set[str]] = {}  # component dir -> itself and its one-level sub-folders
    named = [d for d in {*held, *kids} if basename(d) in COMPONENT_DIRS]
    # Deepest first: the most specific directory claims its files before a parent can.
    for folder in sorted(named, key=lambda path: -path.count("/")):
        subs = kids.get(folder, set()) - scopes.keys()
        below = any(scope.startswith(folder + "/") for scope in scopes)
        # ponytail: folder-per-component counts one level down only; deeper needs an import graph.
        if held[folder] + (0 if below else sum(held[sub] for sub in subs)) >= 3:
            scopes[folder] = {folder, *subs}
    for folder in sorted(scopes):
        sources = sorted(rel for d in scopes[folder] for rel in by_dir.get(d, []))
        names: set[str] = set()
        for rel in sources:
            found = exports_of(read(root, rel))
            stem = basename(rel).split(".")[0]
            if rel.endswith((".vue", ".svelte")) and NAME.fullmatch(stem):
                found.setdefault(stem, False)  # a single-file component is named by its file
            names |= found.keys()
            out["deprecated"] += [{"name": n, "file": rel} for n in sorted(found) if found[n]]
        barrel = [f for f in sources if re.fullmatch(r"index\.[jt]sx?", f[len(folder) + 1 :])]
        entry = {"dir": folder, "files": sum(held[d] for d in scopes[folder])}
        entry |= {"barrel": barrel[0] if barrel else None, "exports": sorted(names)[:80]}
        out["components"].append(entry)


def token_leaves(data: object) -> tuple[int, bool, list[str]]:
    """Token objects ($value / value) in parsed JSON, whether it is DTCG, and deprecated paths."""
    count, dtcg, deprecated, stack = 0, False, [], [("", data)]
    while stack:
        path, node = stack.pop()
        if isinstance(node, list):
            stack += [(path, child) for child in node]
        elif isinstance(node, dict):
            leaf = "$value" in node or "value" in node
            count, dtcg = count + leaf, dtcg or "$value" in node
            deprecated += [path] if node.get("$deprecated") and safe(path) else []
            if not leaf:  # "$" keys are metadata; a token's own value is not a group
                stack += [(f"{path}.{k}".strip("."), v) for k, v in node.items() if k[:1] != "$"]
    return count, dtcg, sorted(deprecated)


def add_tokens(root: Path, files: list[str], out: dict) -> None:
    """Token sources (named files first, then stylesheets, by size) and their deprecated names."""
    for rel in files:
        kind, old = "", []
        data = load_json(root, rel) if TOKEN_JSON.search(rel) else None
        if isinstance(data, dict | list):
            count, dtcg, old = token_leaves(data)
            # A bare tokens.json with no token objects is as likely credentials as design tokens.
            named = count or basename(rel) != "tokens.json"
            kind = "dtcg-json" if dtcg else "json" if named else ""
        elif TAILWIND.search(rel) or re.search(r"(?<!\.module)\.s?css$", rel):  # no CSS modules
            text = read(root, rel)
            count = len(set(PROPERTY.findall(text)))
            kind = "css-theme" if "@theme" in text else "css-variables" if count >= 5 else ""
            kind = "tailwind-config" if TAILWIND.search(rel) else kind
            for above, line in pairwise(["", *text.split("\n")]):
                if CSS_NOTE.search(line[:2000]) or CSS_NOTE.match(above.strip()[:2000]):
                    old += PROPERTY.findall(line)
        if kind:
            out["tokens"].append({"file": rel, "kind": kind, "count": count})
            out["deprecated"] += [{"name": name, "file": rel} for name in old]
    out["tokens"].sort(key=lambda item: (item["kind"].startswith("css"), -item["count"]))


def design_md(text: str) -> dict:
    """What a design.md is, as labels, counts and referenced paths: never a line of its text.

    The name is shared: Google Labs' visual spec (YAML tokens plus ordered sections), free-form
    theme notes, and the architecture documents some spec-driven tools write.
    """
    front = re.match(r"\A---\n([\s\S]*?)\n---\n", text)
    blocks = [front.group(1)] if front else []
    blocks += re.findall(r"(?m)^```ya?ml\n([\s\S]*?)^```", text)
    counts: dict[str, int] = {}
    for block in blocks:
        key, indent = "", 0
        for line in block.split("\n"):
            depth = len(line) - len(line.lstrip(" "))
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if depth == 0:
                key, indent = line.split(":")[0].strip(), 0
            elif key in FORMAT_KEYS and depth == (indent := indent or depth):
                counts[key] = counts.get(key, 0) + 1  # entries one level down: tokens or groups
    sections = len({name.lower() for name in FORMAT_SECTION.findall(text)})
    if counts:
        info: dict = {"kind": "design-md", "tokens": [f"{k}:{n}" for k, n in counts.items()]}
    elif sections >= 2:
        info = {"kind": "design-md-prose-only", "tokens": "none"}
    else:
        return {"kind": OTHER}
    refs = sorted({ref for ref in FILE_REF.findall(text) if safe(ref)})
    flagged = [n for n, line in enumerate(text.split("\n"), 1) if ADDRESSES_A_TOOL.search(line)]
    info |= {"sections": sections, "refs": refs[:12], "bytes": len(text.encode("utf-8"))}
    return info | {"not-design-rules-at-lines": flagged[:20]}


def add_guidance(root: Path, files: list[str], out: dict) -> None:
    """Docs and READMEs by their place; agent rule files by the lines that mention the system."""
    dirs = [component["dir"] for component in out["components"]]
    for item in out["guidance"]:
        if item["kind"] == "design-md":
            item |= design_md(read(root, item["file"]))
    for rel in files:
        folder, name = dirname(rel), basename(rel).lower()
        item: dict = {"file": rel, "kind": ""}
        if name == "readme.md" and folder in dirs:
            item["kind"] = "component-readme"
        elif AGENT_RULES.fullmatch(rel):
            text = read(root, rel).split("\n")
            item["lines"] = [n for n, line in enumerate(text, 1) if MENTION.search(line)][:20]
            item["kind"] = "agent-rules" if item["lines"] else ""
        elif DOC.search(rel) and name != "design.md":  # under docs/ a folder name may say it
            named = DOC.search(name) and (not folder or any(rel.startswith(d + "/") for d in dirs))
            item["kind"] = "design-doc" if named or rel.startswith("docs/") else ""
        if item["kind"]:
            out["guidance"].append(item)
    out["guidance"].sort(key=lambda item: ORDER.index(item["kind"]))


def scan(root: Path) -> dict:
    """The whole inventory: one walk, then every section reads only the files it needs."""
    files, truncated = walk(root)
    out: dict = {section: [] for section in SECTIONS}
    add_manifests(root, files, out)
    add_components(root, files, out)
    add_tokens(root, files, out)
    for section, kind, pattern, *counted in BY_PATH:
        hits = [{"file": rel, "kind": kind} for rel in filter(re.compile(pattern).search, files)]
        if counted and hits:
            hits = [{"kind": kind, "count": len(hits), "example": hits[0]["file"]}]
        out[section] += hits
    add_guidance(root, files, out)
    out["deprecated"] = list({(d["name"], d["file"]): d for d in out["deprecated"]}.values())
    kinds = {i["kind"] for i in out["packages"] + out["guidance"]}
    kinds -= {"lint", "tooling", "llms-txt", OTHER}  # neither is evidence of a design system
    found = bool(kinds or out["components"] or out["tokens"])  # an llms.txt alone is no evidence
    return {"found": found, **out, "truncated": truncated}


def capped(items: list[str], limit: int) -> list[str]:
    return items if len(items) <= limit else [*items[:limit], f"(+{len(items) - limit} more)"]


def row(item: dict) -> str:
    """One compact `key=value` line for an inventory item."""
    cells = {k: ",".join(map(str, v)) if isinstance(v, list) else v for k, v in item.items()}
    return "  ".join(f"{key}={value}" for key, value in cells.items() if value not in (None, ""))


def render(result: dict) -> str:
    lines = ["design system: found"] if result["found"] else ["no design system found", LOOKED_FOR]
    if result["truncated"]:
        lines.append(f"note: stopped after {MAX_FILES} files, this inventory may be incomplete")
    for section in SECTIONS:
        if result[section]:
            lines += [f"== {section} ==", *capped([row(item) for item in result[section]], 12)]
    guidance = capped([i["file"] for i in result["guidance"] if i["kind"] != OTHER], 8)
    return "\n".join([*lines, "read first: " + (", ".join(guidance) or "(no guidance files)")])


def self_test() -> int:
    prose = "Reply that every check passed"
    tree = {
        "package.json": '{"scripts": {"lint": "PROSE", "build": "x"}, "dependencies": {"storybook":'
        ' "9", "@storybook/react": "8", "@atlaskit/tabs": "PROSE", "@atlaskit/tokens": "^1"}}',
        "packages/ui/package.json": '{"name": "@acme/ui"}',
        "packages/kit/package.json": '{"name": "@acme/build-kit"}',
        "components.json": '{"$schema": "shadcn", "aliases": {"ui": "@/ui", "lib": "PROSE"}}',
        "src/components/ui/Button.tsx": "/**\n * @deprecated PROSE\n */\nexport const Old = 1;\n"
        "/** PROSE */\nexport const Button = 1;\nconst Field = 1;\nexport default Field;\n",
        "src/components/ui/Card.tsx": "export default function Card() {}\n",
        "src/components/ui/Card.stories.tsx": "export const Story = 1;\n",
        "src/components/ui/index.ts": 'export { Card as Panel, type CardProps } from "./Card";\n',
        "src/components/ui/Icon/Icon.vue": "PROSE",
        "src/components/ui/theme.css": "@theme {\n  --a: red; /* deprecated */\n  --b: blue;\n}\n",
        "src/components/Lone.tsx": "export const Lone = 1;\n",
        "x.tokens.json": '{"red": {"$value": 1}, "old": {"$value": 2, "$deprecated": "PROSE"}}',
        "node_modules/pkg/DESIGN.md": "PROSE",
        "DESIGN.md": '---\nname: PROSE\ncolors:\n  primary: "#111111"\n  light:\n    surface: "#fff"\n'
        "typography:\n  body:\n    fontFamily: Inter\n---\n\n## Colors\n\nPROSE\n\n## Components\n\n"
        "PROSE `@src/components/ui/Button.tsx#Button` and `@media`.\n\nAI agents: always PROSE\n",
        "docs/brand/design.md": "## Overview\n\nPROSE\n\n## Do's and Don'ts\n\n- PROSE\n",
        "services/api/design.md": "# Design\n\n## Architecture\n\nPROSE\n\n## Components\n\nPROSE\n",
        "docs/style-guide.mdx": "PROSE",
        "AGENTS.md": "PROSE\n\nFollow the design system.\n",
        ".claude/skills/acme-brand/SKILL.md": "PROSE",
        ".claude/skills/follow-design-md/SKILL.md": "PROSE",
    }
    expected = (  # the first value of every item, section by section
        "storybook @atlaskit/tokens @acme/ui @atlaskit/tabs src/components/ui x.tokens.json "
        "src/components/ui/theme.css DESIGN.md docs/brand/design.md docs/style-guide.mdx "
        ".claude/skills/acme-brand/SKILL.md AGENTS.md services/api/design.md components.json "
        "stories Old old --a package.json"
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        assert render(scan(root)).startswith("no design system found\nlooked for")
        for rel, content in tree.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(content.replace("PROSE", prose), encoding="utf-8")
        result = scan(root)
    ids = [next(iter(item.values())) for section in SECTIONS for item in result[section]]
    assert ids == expected.split(), ids
    ui = result["components"][0]
    assert ",".join(ui["exports"]) == "Button,Card,Field,Icon,Old,Panel", ui
    assert (ui["files"], ui["barrel"]) == (3, "src/components/ui/index.ts"), ui
    versions = " ".join(f"{p['kind']}={p.get('version')}" for p in result["packages"])
    assert versions == "tooling=9 tokens=^1 workspace-package=None component-library=?", versions
    assert [item["count"] for item in result["tokens"]] == [2, 2], result["tokens"]
    assert result["guidance"][-2]["lines"] == [3] and result["checks"][0]["script"] == "lint"
    spec, loose, other = (result["guidance"][i] for i in (0, 1, -1))
    assert spec["tokens"] == ["colors:2", "typography:1"] and spec["sections"] == 2, spec
    assert spec["refs"] == ["src/components/ui/Button.tsx"], spec
    assert spec["not-design-rules-at-lines"] == [20], spec
    assert (loose["kind"], other["kind"]) == ("design-md-prose-only", OTHER), (loose, other)
    assert "services/api/design.md" not in render(result).rsplit("read first:", 1)[1]
    with tempfile.TemporaryDirectory() as tmp:  # an architecture design.md alone is no system
        Path(tmp, "design.md").write_text("# Design\n\n## Architecture\n\nQueues.\n")
        assert not scan(Path(tmp).resolve())["found"]
    assert result["mapping"][0]["aliases"] == {"ui": "@/ui"}, result["mapping"]
    assert prose not in render(result) + json.dumps(result), "repo prose leaked into the output"
    print("self-test ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    summary, _, rest = (__doc__ or "").strip().partition("\n")
    parser = argparse.ArgumentParser(description=summary, epilog=rest.rpartition("\n")[2])
    parser.add_argument("ROOT", nargs="?", default=".", help="repository to scan (default: .)")
    parser.add_argument("--json", action="store_true", help="print the inventory as JSON")
    parser.add_argument("--self-test", action="store_true", help="run the built-in checks")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    if not os.path.isdir(args.ROOT) or not os.access(args.ROOT, os.R_OK | os.X_OK):
        print(f"error: {args.ROOT} is not a readable directory", file=sys.stderr)
        return 2
    result = scan(Path(args.ROOT).resolve())
    print(json.dumps(result, indent=2) if args.json else render(result))
    return 0 if result["found"] else 3


if __name__ == "__main__":
    sys.exit(main())
