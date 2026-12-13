#!/bin/sh
set -e
black --check stairclymer tests
pylint stairclymer tests
pytest tests --pysayme --pysayme-behaviour --timeout=0 -k pysayme -p no:xdist -q
pytest tests -n auto -q -rs --cov=stairclymer --cov-fail-under=85
