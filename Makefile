.PHONY: install test lint audit check run

install:
	python -m pip install -e '.[dev]'

test:
	python -m pytest

lint:
	python -m ruff check .

audit:
	python -m pip_audit -r requirements.txt

check:
	cio-briefing --config config/example.yaml --data-dir data/sample --check-only

run:
	cio-briefing --config config/example.yaml --data-dir data/sample --output output/briefing.md
