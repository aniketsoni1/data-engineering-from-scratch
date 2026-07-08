# Convenience entry points. Everything also works as plain python commands
# (see README) so Windows users without make are never blocked.
.PHONY: setup lint format test audit quiz catalog counts pipeline quality all

setup:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

test:
	pytest

audit:
	python scripts/audit_lessons.py

quiz:
	python scripts/validate_quiz_schema.py

catalog:
	python scripts/build_catalog.py

counts:
	python scripts/check_readme_counts.py

pipeline:
	python scripts/run_sample_pipeline.py

quality:
	python scripts/generate_data_quality_report.py

all: lint test audit quiz catalog counts
