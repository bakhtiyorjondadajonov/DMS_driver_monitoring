.PHONY: dev test lint hal-lint fmt clean

dev:
	pip install -r requirements.txt && pip install -e .

test:
	pytest

lint:
	ruff check dms/ tests/

hal-lint:
	python scripts/hal_lint.py

fmt:
	ruff format dms/ tests/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
