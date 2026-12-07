# Wiring the lint as a gate

The skill's install location is not available in CI or to teammates, so the
gate runs a copy that lives in the repository. Create it once:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/ds_lint.py" init --dir design-system
```

That writes `design-system/ds_lint.py` (stdlib-only, no install step) and a
starter `design-system/lint.json` if there is none. It refuses to overwrite a
`ds_lint.py` that differs from the skill's own; look at the difference before
passing `--force`. Review the detected token files in the config, then pick
the layers below, and only the ones the owner asked for.

Every snippet is the part to add, not a whole file. Merge it into the file
the repo already has (its `scripts`, its `repos` list, its `PostToolUse`
hooks) and keep everything else; create the file only when there is none.
Change the two paths if yours differ and nothing else. Never paste a branch
name, a pull-request title or any other outside text into a workflow command.

## 1. One command (always)

`package.json`:

```json
{ "scripts": { "lint:design": "python3 design-system/ds_lint.py --config design-system/lint.json" } }
```

No `package.json`? Use a `Makefile` target with the same command. One named
command is what people, hooks and CI all call.

## 2. CI (the enforcement)

`.github/workflows/design-system.yml`:

```yaml
name: design-system
on:
  pull_request:
permissions:
  contents: read
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: python3 design-system/ds_lint.py --config design-system/lint.json
```

Where the repository's policy asks for it, reference the action by commit SHA instead of by tag.
The job needs no secrets and no write permission.

Know what this does not protect against: a pull request runs its own copy of
the linter, the config and the token files, so a change to any of them can
make the job pass. Two repository settings close that, and both are the
owner's to make: mark the job as a required status check on the protected
branch, and require owner review (`CODEOWNERS` entries) for `design-system/`,
for the workflow file itself, and for every token source and map that
`lint.json` lists, wherever they live.

## 3. Pre-commit (the convenience)

`.pre-commit-config.yaml`:

```yaml
repos:
  - repo: local
    hooks:
      - id: design-system-lint
        name: design-system lint
        entry: python3 design-system/ds_lint.py --config design-system/lint.json
        language: system
        pass_filenames: false
        always_run: true
```

It runs on every commit, including one that only touches a token file or
`lint.json`.

A commit hook can be skipped, which is why CI is the gate and this is not.

## 4. Agent hook (feedback while editing)

Claude Code, `.claude/settings.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$CLAUDE_PROJECT_DIR/design-system/ds_lint.py\" --hook --config \"$CLAUDE_PROJECT_DIR/design-system/lint.json\"",
            "timeout": 30
          }
        ]
      }
    ]
  }
}
```

`--hook` reads the edited file's path from the hook event, lints that file
only, and exits 2 with the findings on stderr so the agent sees them on its
next step. In hook mode a missing or broken config exits 0 on purpose, so a
half-configured repo never blocks an edit; CI is where a broken config fails.
A hook runs a script from the repository on every edit: add it only when the
owner asks, and review changes to hook configuration like code.

## Prove the gate before trusting it

1. Note what the command reports now (a backlog may already make it exit 1).
2. Add a raw colour to one source file.
3. Run the command. It must exit 1 and name that file and line.
4. Remove the colour. The earlier result must come back.
5. Run `python3 design-system/ds_lint.py --self-test`: it exercises every rule.

A gate nobody has seen fail is not known to work.

## Adopting on a codebase with a backlog

Do not switch the rules off. Lint the paths that are already clean, or the
files a change touches, by passing them as arguments, and widen `include` as
the backlog shrinks. Exceptions go in `allowColors` with a reason, decided by
the owner.
