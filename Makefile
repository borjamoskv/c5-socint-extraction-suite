.PHONY: test check lint install clean

PYTHON ?= python3

test:
	$(PYTHON) -m unittest discover -s tests -v

check: test
	$(PYTHON) -m py_compile src/socint/*.py bin/socint tests/*.py scripts/*.py

lint:
	ruff check .

install:
	$(PYTHON) -m pip install -e .

clean:
	rm -rf build/ dist/ *.egg-info .eggs src/*.egg-info tests/__pycache__ src/socint/__pycache__
