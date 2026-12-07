.PHONY: check validate lint evals test visuals visuals-check hooks live release-check

## check: run every quality gate (what CI runs)
check: validate lint evals test visuals-check

## validate: validate SKILL.md files, evals, security rules, and plugin manifests
validate:
	python3 scripts/validate_skills.py

## lint: ruff over the Python in this repo (config: ruff.toml)
#  uvx runs the pinned version with no local install; a PATH ruff is the fallback
#  and refuses to run if it is the wrong version (required-version in ruff.toml).
lint:
	@if command -v uvx >/dev/null 2>&1; then \
		uvx --from 'ruff==0.15.10' ruff check . && uvx --from 'ruff==0.15.10' ruff format --check .; \
	else \
		ruff check . && ruff format --check .; \
	fi

## evals: score every trigger case against every description (routing + ratchet)
#  --min-rank1 is the checked-in ratchet floor: raise it deliberately as the
#  number improves, never lower it to get green. Add the flag once the repo has
#  a few skills and a number worth defending.
evals:
	python3 scripts/run_evals.py

## test: self-checks for the scorer and the security rules
test:
	python3 scripts/test_run_evals.py
	python3 scripts/test_validate_skills.py
	python3 scripts/test_live_evals.py

## visuals-check: the visuals still match their sources and the evidence records
#  Stdlib only: the demo is cut from a real run, the results table and the pitch equal the
#  latest outcome records. Recompiles the storyboard too when cast-storyboard is installed.
visuals-check:
	python3 scripts/render_visuals.py --self-test
	python3 scripts/render_visuals.py --check

## visuals: regenerate the README demo, the overview picture and the social preview card
#  Authoring-time, like `live`: needs the terminaltor and diagram-skills skills plus
#  `agg` and `rsvg-convert`. One pipeline, one theme; docs/visuals.md has the detail.
visuals:
	python3 scripts/render_visuals.py

## live: measure every skill against a real agent — routing, then outcome
#  Needs a logged-in `claude` CLI and spends quota, so it is never part of `check`
#  and never runs in CI. Appends to skills/<name>/evals/evidence.jsonl.
live:
	@python3 scripts/live_evals.py route; r=$$?; \
	python3 scripts/live_evals.py lift; l=$$?; \
	exit $$(( r > l ? r : l ))

## release-check: the gate, plus current and passing live evidence for every skill
release-check: check
	python3 scripts/live_evals.py status --require

## hooks: install the commit-time layer (pre-commit + pre-push)
hooks:
	pre-commit install --install-hooks
