#!/bin/sh
. "$(dirname "$0")/setup.sh"
exec python -m pytest -v -s --tb=short --durations=0 test_acceptance.py
