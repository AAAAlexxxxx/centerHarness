#!/bin/sh
set -eu

# Compatibility entrypoint; the implementation lives in Python.
exec /opt/venv/bin/python -m dsh_code_locator.entrypoint "$@"
