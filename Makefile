# Offline checks. `make check` must stay under 60 seconds (TEST-RESULTS H3).
PY ?= uv run --frozen python
RUFF ?= uv run --frozen ruff

.PHONY: check test lint semak site format hooks

check: semak lint test site

test:
	$(PY) -m unittest discover -s tests -t . -v

lint:
	$(RUFF) check .
	$(RUFF) format --check .

semak:
	$(PY) -m aktuari semak

# Build the site from the offline fixture model (no key, no network).
site:
	$(PY) -m aktuari bina --fixture

format:
	$(RUFF) format .
	$(RUFF) check --fix .

# Block commits that contain secrets (needs gitleaks on PATH).
hooks:
	git config core.hooksPath scripts/hooks
