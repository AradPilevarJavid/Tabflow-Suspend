#!/bin/sh
set -eu
prefix=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PYTHONPATH="$prefix/share/tabflow-suspend${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONPATH
exec "${TABFLOW_PYTHON:-python3}" -m tabflow.gui "$@"
