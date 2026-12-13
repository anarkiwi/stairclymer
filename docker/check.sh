#!/bin/sh
set -e
black --check stepwise tests
pylint stepwise tests
pytest tests --pysayme --pysayme-behaviour --timeout=0 -k pysayme -p no:xdist -q
pytest tests -n auto -q -rs --cov=stepwise --cov-fail-under=85
