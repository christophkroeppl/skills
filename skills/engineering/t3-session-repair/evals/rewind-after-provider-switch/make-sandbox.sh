#!/usr/bin/env bash
set -eu
python3 -I "$(dirname "$0")/make_sandbox.py" "${1:-sandbox}"
