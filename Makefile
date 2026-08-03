.PHONY: install run test lint format

install:
	python -m pip install -e '.[dev]'

run:
	uvicorn app.main:app --reload

test:
	pytest

lint:
	ruff check .

format:
	ruff format .

