#!/bin/sh
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -x "$root/.venv/bin/python" ]; then
    exec "$root/.venv/bin/python" -B -X utf8 "$root/zspark.py" "$@"
fi
exec python3 -B -X utf8 "$root/zspark.py" "$@"
