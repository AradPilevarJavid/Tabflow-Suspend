#!/bin/sh
set -eu
script=$(readlink -f -- "$0")
bin_dir=$(CDPATH= cd -- "$(dirname -- "$script")" && pwd)
prefix=$(CDPATH= cd -- "$bin_dir/.." && pwd)
PYTHONPATH="$prefix${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
exec "${TABFLOW_PYTHON:-python3}" -m tabflow.gui "$@"
