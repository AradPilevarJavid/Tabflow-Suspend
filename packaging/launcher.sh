#!/bin/sh
set -eu
script=$(readlink -f -- "$0")
bin_dir=$(CDPATH= cd -- "$(dirname -- "$script")" && pwd)
exec "${TABFLOW_PYTHON:-python3}" "$bin_dir/../main.py" "$@"
