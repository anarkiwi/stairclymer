#!/bin/sh
set -e
black --check stairclymer tests
pylint stairclymer tests
pysayme check --behaviour
pytest tests -n auto -q -rs --cov=stairclymer --cov-fail-under=85
