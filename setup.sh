#!/usr/bin/env bash
#
# TabFlow setup helper.
#
# Installs the pieces you ask for and nothing else:
#   * the command-line app needs only the Python standard library
#   * the web backend needs a virtual environment with FastAPI/uvicorn
#   * the web frontend needs Node.js 22+ and npm
#
# Run "./setup.sh --help" for every option.

set -euo pipefail

readonly SCRIPT_VERSION="1.0.0"
readonly ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
readonly BACKEND="$ROOT/web_demo/backend"
readonly FRONTEND="$ROOT/web_demo/frontend"

# ---------------------------------------------------------------- defaults

TARGET_CLI=0
TARGET_BACKEND=0
TARGET_FRONTEND=0
TARGET_SET=0

PYTHON="${TABFLOW_PYTHON:-python3}"
PYTHON_MIN="${TABFLOW_PYTHON_MIN:-3.10}"
VENV_DIR="${TABFLOW_VENV:-$BACKEND/.venv}"
USE_VENV=1
SYSTEM_SITE_PACKAGES=0
INSTALL_DEV=0
PIP_ARGS=()
PIP_UPGRADE=0
UPGRADE_PIP=0

NPM="${TABFLOW_NPM:-npm}"
NODE_MIN="${TABFLOW_NODE_MIN:-22}"
INSTALL_MODE="${TABFLOW_INSTALL_MODE:-auto}"
OMIT_DEV=0
NPM_ARGS=()
WITH_PLAYWRIGHT=0

API_ORIGIN="${TABFLOW_API_ORIGIN:-}"
WRITE_ENV=1

DO_CHECK=0
DRY_RUN=0
FORCE=0
CLEAN=0
VERIFY=1
QUIET=0
VERBOSE=0

FAILURES=0
extra=()

# ---------------------------------------------------------------- output

if [[ -t 1 && -z "${NO_COLOR:-}" && "${TERM:-dumb}" != "dumb" ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_DIM=$'\033[2m'
  C_CYAN=$'\033[36m'; C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_RED=$'\033[31m'
else
  C_RESET=''; C_BOLD=''; C_DIM=''; C_CYAN=''; C_GREEN=''; C_YELLOW=''; C_RED=''
fi

log() {
  if (( QUIET )); then return 0; fi
  printf '%s\n' "$*"
  return 0
}

step() {
  if (( QUIET )); then return 0; fi
  printf '\n%s==>%s %s%s%s\n' "$C_CYAN" "$C_RESET" "$C_BOLD" "$*" "$C_RESET"
  return 0
}

detail() {
  if (( QUIET )); then return 0; fi
  printf '    %s\n' "$*"
  return 0
}

ok() {
  if (( QUIET )); then return 0; fi
  printf '  %s✓%s %s\n' "$C_GREEN" "$C_RESET" "$*"
  return 0
}

warn() {
  printf '  %swarning:%s %s\n' "$C_YELLOW" "$C_RESET" "$*" >&2
  return 0
}

fail() {
  printf '  %serror:%s %s\n' "$C_RED" "$C_RESET" "$*" >&2
  FAILURES=$((FAILURES + 1))
  return 0
}

die() {
  printf '%serror:%s %s\n' "$C_RED" "$C_RESET" "$*" >&2
  exit 1
}

print_cmd() {
  local out="" arg
  for arg in "$@"; do
    out+=" $(printf '%q' "$arg")"
  done
  printf '%s' "${out# }"
}

# run COMMAND...  executes (or, in dry-run mode, prints) a command.
run() {
  if (( DRY_RUN )); then
    printf '  %s[dry-run]%s %s\n' "$C_DIM" "$C_RESET" "$(print_cmd "$@")" >&2
    return 0
  fi
  if (( VERBOSE )); then
    printf '  %s$%s %s\n' "$C_DIM" "$C_RESET" "$(print_cmd "$@")" >&2
  fi
  "$@"
}

# run_in DIR COMMAND...  same as run, but from another working directory.
run_in() {
  local dir=$1; shift
  if (( DRY_RUN )); then
    printf '  %s[dry-run]%s (cd %q && %s)\n' "$C_DIM" "$C_RESET" "$dir" "$(print_cmd "$@")" >&2
    return 0
  fi
  if (( VERBOSE )); then
    printf '  %s$%s (cd %q && %s)\n' "$C_DIM" "$C_RESET" "$dir" "$(print_cmd "$@")" >&2
  fi
  ( cd "$dir" && "$@" )
}

have() { command -v "$1" >/dev/null 2>&1; }

# version_ge A B -> true when A >= B. Pure bash so there is no dependency
# on "sort -V", which older macOS builds lack.
version_ge() {
  local IFS=.
  local -a left=($1) right=($2)
  local i x y
  for ((i = 0; i < ${#right[@]}; i++)); do
    x=${left[i]:-0}; y=${right[i]:-0}
    x=${x%%[!0-9]*}; y=${y%%[!0-9]*}
    x=${x:-0}; y=${y:-0}
    if ((10#$x > 10#$y)); then return 0; fi
    if ((10#$x < 10#$y)); then return 1; fi
  done
  return 0
}

# ---------------------------------------------------------------- usage

usage() {
  cat <<'EOF'
TabFlow setup installer.

Usage:
  ./setup.sh [TARGETS] [OPTIONS]

Targets (default: --all):
  --all                 CLI check, backend virtual environment, frontend packages
  --cli                 Only check the Python interpreter used by main.py
  --backend             Create the virtual environment and install FastAPI/uvicorn
  --frontend            Install the Next.js frontend packages
  --web                 Backend and frontend, without the CLI target

Python and the backend:
  --python CMD          Interpreter used to create the venv (default: $TABFLOW_PYTHON or python3)
  --python-min VER      Minimum interpreter version (default: $TABFLOW_PYTHON_MIN or 3.10)
  --venv DIR            Virtual environment location (default: web_demo/backend/.venv)
  --no-venv             Install into --python directly instead of a fresh venv
  --system-site-packages
                        Give the venv access to globally installed packages
  --dev, --test         Also install web_demo/backend/requirements-test.txt
  --upgrade             Pass --upgrade to pip (reinstall to the pinned versions)
  --upgrade-pip         Update pip inside the environment before installing
  --pip-args "ARGS"     Extra arguments handed to every pip invocation
  --pip-index URL       Shortcut for --pip-args "--index-url URL"
  --offline             Shortcut for --pip-args "--no-index", for a warm pip cache

Node.js and the frontend:
  --npm CMD             npm-compatible command to use (default: $TABFLOW_NPM or npm)
  --node-min VER        Minimum Node.js version (default: $TABFLOW_NODE_MIN or 22)
  --install-mode MODE   auto | ci | install | none (default: $TABFLOW_INSTALL_MODE or auto)
                        auto uses "npm ci" when node_modules is absent and
                        "npm install" when it already exists
  --omit-dev            Skip devDependencies (no lint, typecheck, or e2e tests)
  --npm-args "ARGS"     Extra arguments handed to every npm invocation
  --playwright          Also download the Chromium build used by the e2e tests

Configuration:
  --api-origin URL      Write TABFLOW_API_ORIGIN into web_demo/frontend/.env.local
                        (must be an http(s) origin, no path)
  --no-env              Leave web_demo/frontend/.env.local untouched

Behaviour:
  --check               Report toolchain readiness and exit; install nothing
  --dry-run             Print every command instead of running it
  --force               Recreate the venv and node_modules from scratch
  --clean               Remove the venv, node_modules, .next, and caches first
  --no-verify           Skip the post-install import and layout checks
  --quiet               Only print warnings and errors
  --verbose             Echo every command before it runs
  -h, --help            Show this help
  --version             Show the script version

Environment:
  TABFLOW_PYTHON, TABFLOW_VENV, TABFLOW_NPM, TABFLOW_API_ORIGIN,
  TABFLOW_PYTHON_MIN, TABFLOW_NODE_MIN, TABFLOW_INSTALL_MODE,
  NO_COLOR
  Every value option also accepts --option=value form.

Examples:
  ./setup.sh --check
  ./setup.sh --web --dev
  ./setup.sh --frontend --install-mode ci --playwright
  ./setup.sh --backend --venv .venv --python python3.12
  ./setup.sh --clean --all --force
  ./setup.sh --cli --python /opt/homebrew/bin/python3.13
EOF
}

# ---------------------------------------------------------------- arguments

while (( $# )); do
  case "$1" in
    -h|--help) usage; exit 0 ;;
    --version) printf 'setup.sh %s\n' "$SCRIPT_VERSION"; exit 0 ;;

    --all) TARGET_SET=1; TARGET_CLI=1; TARGET_BACKEND=1; TARGET_FRONTEND=1; shift ;;
    --cli) TARGET_SET=1; TARGET_CLI=1; shift ;;
    --backend) TARGET_SET=1; TARGET_BACKEND=1; shift ;;
    --frontend) TARGET_SET=1; TARGET_FRONTEND=1; shift ;;
    --web) TARGET_SET=1; TARGET_BACKEND=1; TARGET_FRONTEND=1; shift ;;

    --python|--python-min|--venv|--pip-args|--pip-index|--npm|--node-min|--install-mode|--npm-args|--api-origin)
      if (( $# < 2 )); then die "$1 requires a value"; fi
      case "$1" in
        --python) PYTHON=$2 ;;
        --python-min) PYTHON_MIN=$2 ;;
        --venv) VENV_DIR=$2; USE_VENV=1 ;;
        --pip-args) read -r -a extra <<<"$2"; PIP_ARGS+=(${extra[@]+"${extra[@]}"}) ;;
        --pip-index) PIP_ARGS+=("--index-url" "$2") ;;
        --npm) NPM=$2 ;;
        --node-min) NODE_MIN=$2 ;;
        --install-mode) INSTALL_MODE=$2 ;;
        --npm-args) read -r -a extra <<<"$2"; NPM_ARGS+=(${extra[@]+"${extra[@]}"}) ;;
        --api-origin) API_ORIGIN=$2 ;;
      esac
      shift 2 ;;

    --python=*) PYTHON=${1#*=}; shift ;;
    --python-min=*) PYTHON_MIN=${1#*=}; shift ;;
    --venv=*) VENV_DIR=${1#*=}; USE_VENV=1; shift ;;
    --pip-args=*) read -r -a extra <<<"${1#*=}"; PIP_ARGS+=(${extra[@]+"${extra[@]}"}); shift ;;
    --pip-index=*) PIP_ARGS+=("--index-url" "${1#*=}"); shift ;;
    --npm=*) NPM=${1#*=}; shift ;;
    --node-min=*) NODE_MIN=${1#*=}; shift ;;
    --install-mode=*) INSTALL_MODE=${1#*=}; shift ;;
    --npm-args=*) read -r -a extra <<<"${1#*=}"; NPM_ARGS+=(${extra[@]+"${extra[@]}"}); shift ;;
    --api-origin=*) API_ORIGIN=${1#*=}; shift ;;

    --no-venv) USE_VENV=0; shift ;;
    --system-site-packages) SYSTEM_SITE_PACKAGES=1; shift ;;
    --dev|--test) INSTALL_DEV=1; shift ;;
    --upgrade) PIP_UPGRADE=1; shift ;;
    --upgrade-pip) UPGRADE_PIP=1; shift ;;
    --offline) PIP_ARGS+=("--no-index"); shift ;;
    --omit-dev) OMIT_DEV=1; shift ;;
    --playwright) WITH_PLAYWRIGHT=1; shift ;;
    --no-env) WRITE_ENV=0; shift ;;

    --check) DO_CHECK=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force) FORCE=1; shift ;;
    --clean) CLEAN=1; shift ;;
    --no-verify) VERIFY=0; shift ;;
    --quiet) QUIET=1; shift ;;
    --verbose) VERBOSE=1; shift ;;

    --) shift; break ;;
    -*) die "unknown option: $1 (try --help)" ;;
    *)
      if [[ "$1" == *=* ]]; then die "unknown option: $1 (try --help)"; fi
      die "unexpected argument: $1 (this script takes options only; try --help)"
      ;;
  esac
done

if (( $# )); then die "unexpected argument: $1 (try --help)"; fi

if (( TARGET_SET == 0 )); then
  TARGET_CLI=1; TARGET_BACKEND=1; TARGET_FRONTEND=1
fi

case "$INSTALL_MODE" in
  auto|ci|install|none) ;;
  *) die "--install-mode must be one of: auto, ci, install, none" ;;
esac

if (( WITH_PLAYWRIGHT && ! TARGET_FRONTEND )); then
  die "--playwright needs the frontend target (add --frontend or --all)"
fi

if (( WRITE_ENV && TARGET_FRONTEND == 0 )) && [[ -n "$API_ORIGIN" ]]; then
  die "--api-origin needs the frontend target (add --frontend or --all)"
fi

if [[ -n "$API_ORIGIN" && ! "$API_ORIGIN" =~ ^https?://[^/?#@]+/?$ ]]; then
  die "--api-origin must look like http://host:port (no path, credentials, query, or fragment)"
fi

if (( QUIET && VERBOSE )); then die "--quiet and --verbose are mutually exclusive"; fi

# Resolve a relative venv path against the repository root, not the caller's cwd.
if [[ "$VENV_DIR" != /* ]]; then VENV_DIR="$ROOT/$VENV_DIR"; fi

# ---------------------------------------------------------------- helpers

venv_python() {
  if [[ -x "$VENV_DIR/bin/python" ]]; then
    printf '%s\n' "$VENV_DIR/bin/python"
  elif [[ -x "$VENV_DIR/Scripts/python.exe" ]]; then
    printf '%s\n' "$VENV_DIR/Scripts/python.exe"
  else
    return 1
  fi
}

python_version_of() {
  "$1" -c 'import sys; print("%d.%d.%d" % sys.version_info[:3])' 2>/dev/null
}

command_version() {
  "$1" --version 2>/dev/null | head -n 1
}

remove_path() {
  local path=$1 label=$2
  if [[ -e "$path" ]]; then
    if (( DRY_RUN )); then
      printf '  %s[dry-run]%s would remove %s\n' "$C_DIM" "$C_RESET" "$label" >&2
    else
      rm -rf -- "$path"
      ok "removed $label"
    fi
  fi
}

count_failures() { (( FAILURES == 0 )); }

# ---------------------------------------------------------------- check

check_toolchain() {
  local py_path node_path npm_path py_ver node_ver

  if ! have "$PYTHON"; then
    fail "Python interpreter not found: $PYTHON"
  else
    py_path=$(command -v "$PYTHON")
    py_ver=$(python_version_of "$PYTHON" || true)
    if [[ -z "$py_ver" ]]; then
      fail "cannot run $py_path (is it a broken link or an unsupported build?)"
    elif version_ge "$py_ver" "$PYTHON_MIN"; then
      ok "python  $py_path  ($py_ver >= $PYTHON_MIN)"
    else
      fail "python  $py_path  ($py_ver < required $PYTHON_MIN)"
    fi
  fi

  if (( TARGET_FRONTEND )); then
    if ! have node; then
      fail "Node.js not found on PATH (need >= $NODE_MIN)"
    else
      node_path=$(command -v node)
      node_ver=$(node -p 'process.versions.node')
      if version_ge "$node_ver" "$NODE_MIN"; then
        ok "node    $node_path  (v$node_ver >= $NODE_MIN)"
      else
        fail "node    $node_path  (v$node_ver < required $NODE_MIN)"
      fi
    fi

    if ! have "$NPM"; then
      fail "npm-compatible command not found: $NPM"
    else
      npm_path=$(command -v "$NPM")
      ok "npm     $npm_path  ($(command_version "$NPM"))"
    fi
  fi

  if (( ! TARGET_FRONTEND )); then
    detail "node/npm not required for the selected targets"
  fi

  if (( USE_VENV && TARGET_BACKEND )); then
    if venv_python >/dev/null; then
      ok "venv    $VENV_DIR  (already created)"
    else
      detail "venv    $VENV_DIR  (will be created)"
    fi
  fi
}

# ---------------------------------------------------------------- clean

clean_artifacts() {
  step "Cleaning generated artifacts"
  remove_path "$VENV_DIR" "backend virtual environment"
  remove_path "$FRONTEND/node_modules" "frontend node_modules"
  remove_path "$FRONTEND/.next" "frontend build output"
  remove_path "$FRONTEND/test-results" "Playwright results"
  remove_path "$FRONTEND/playwright-report" "Playwright report"
  remove_path "$FRONTEND/tsconfig.tsbuildinfo" "TypeScript build info"

  if (( DRY_RUN )); then
    detail "would remove __pycache__ directories"
  else
    find "$ROOT" -type d -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
    ok "removed __pycache__ directories"
  fi
}

# ---------------------------------------------------------------- backend

install_backend() {
  local py="$PYTHON" pip_flags=()

  step "Backend (FastAPI)"

  if (( USE_VENV )); then
    if (( FORCE )); then
      remove_path "$VENV_DIR" "existing virtual environment"
    fi
    if ! venv_python >/dev/null; then
      local venv_args=()
      if (( SYSTEM_SITE_PACKAGES )); then venv_args+=("--system-site-packages"); fi
      run "$PYTHON" -m venv ${venv_args[@]+"${venv_args[@]}"} "$VENV_DIR"
    fi
    if (( ! DRY_RUN )); then
      py=$(venv_python) || die "virtual environment at $VENV_DIR is incomplete; rerun with --force"
    fi
    ok "virtual environment: $VENV_DIR"
  elif (( ! DRY_RUN )); then
    if [[ "$("$PYTHON" -c 'import sys; print(sys.prefix == sys.base_prefix)')" == "False" ]]; then
      ok "installing into the active environment: $("$PYTHON" -c 'import sys; print(sys.prefix)')"
    else
      warn "--no-venv installs into $PYTHON itself; use a venv or a container to keep it isolated"
    fi
  fi

  if (( PIP_UPGRADE )); then pip_flags+=("--upgrade"); fi
  pip_flags+=("--disable-pip-version-check")

  if (( UPGRADE_PIP )); then
    run "$py" -m pip install --upgrade pip
  fi

  run "$py" -m pip install "${pip_flags[@]}" ${PIP_ARGS[@]+"${PIP_ARGS[@]}"} -r "$BACKEND/requirements.txt"
  ok "installed backend requirements"

  if (( INSTALL_DEV )); then
    run "$py" -m pip install "${pip_flags[@]}" ${PIP_ARGS[@]+"${PIP_ARGS[@]}"} -r "$BACKEND/requirements-test.txt"
    ok "installed backend test requirements"
  fi

  if (( VERIFY && ! DRY_RUN )); then
    run "$py" -c 'import fastapi, pydantic, uvicorn; print("  fastapi", fastapi.__version__, "| pydantic", pydantic.VERSION, "| uvicorn", uvicorn.__version__)'
    ok "backend imports resolve"
  fi
}

# ---------------------------------------------------------------- frontend

install_frontend() {
  local mode="$INSTALL_MODE" npm_flags=()

  step "Frontend (Next.js)"

  if (( ! DRY_RUN )) && ! have "$NPM"; then
    die "npm-compatible command not found: $NPM"
  fi

  if (( FORCE )); then
    remove_path "$FRONTEND/node_modules" "existing node_modules"
    remove_path "$FRONTEND/.next" "existing build output"
  fi

  if [[ "$mode" == "auto" ]]; then
    if [[ -d "$FRONTEND/node_modules" ]]; then
      mode="install"
    elif [[ -f "$FRONTEND/package-lock.json" ]]; then
      mode="ci"
    else
      mode="install"
    fi
  fi

  if [[ "$mode" == "none" ]]; then
    detail "skipped (--install-mode none)"
  else
    case "$mode" in
      ci) detail "using npm ci (lockfile, reproducible)" ;;
      install) detail "using npm install (incremental)" ;;
    esac
    if (( OMIT_DEV )); then npm_flags+=("--omit=dev"); fi
    run_in "$FRONTEND" "$NPM" "$mode" ${npm_flags[@]+"${npm_flags[@]}"} ${NPM_ARGS[@]+"${NPM_ARGS[@]}"}
    ok "frontend dependencies installed"
  fi

  if (( WITH_PLAYWRIGHT )); then
    run_in "$FRONTEND" "$NPM" exec --yes -- playwright install chromium
    ok "Playwright Chromium installed"
  fi

  if (( VERIFY && ! DRY_RUN )) && [[ "$mode" != "none" ]]; then
    if [[ -d "$FRONTEND/node_modules/next" ]]; then
      ok "next resolves from node_modules"
    else
      fail "next is missing from node_modules (rerun without --omit-dev?)"
    fi
  fi
}

# ---------------------------------------------------------------- env file

write_env() {
  local env_file="$FRONTEND/.env.local"

  if (( ! WRITE_ENV )); then
    detail ".env.local left untouched (--no-env)"
    return 0
  fi

  step "Frontend configuration"

  if [[ -n "$API_ORIGIN" ]]; then
    local origin="${API_ORIGIN%/}"
    local line="TABFLOW_API_ORIGIN=$origin"
    if (( DRY_RUN )); then
      printf '  %s[dry-run]%s would write %q to %s\n' "$C_DIM" "$C_RESET" "$line" "$env_file" >&2
    else
      printf '%s\n' "$line" >"$env_file"
      ok "wrote TABFLOW_API_ORIGIN=$origin to web_demo/frontend/.env.local"
    fi
    return 0
  fi

  if [[ -f "$env_file" ]]; then
    detail "keeping the existing .env.local"
  elif [[ -f "$FRONTEND/.env.example" ]]; then
    run cp "$FRONTEND/.env.example" "$env_file"
    ok "created .env.local from .env.example"
  fi
}

# ---------------------------------------------------------------- summary

summary() {
  if (( DRY_RUN || DO_CHECK )); then return 0; fi

  local py="$PYTHON"
  if (( USE_VENV && TARGET_BACKEND )); then
    py=$(venv_python 2>/dev/null || printf '%s' "$VENV_DIR/bin/python")
  fi

  step "Ready"
  if (( TARGET_CLI )); then
    detail "CLI:       $PYTHON main.py examples/sample1.in"
  fi
  if (( TARGET_BACKEND )); then
    detail "API:       $py -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000"
    if (( INSTALL_DEV )); then
      detail "API tests: $py -m unittest -v web_demo.backend.test_api"
    fi
  fi
  if (( TARGET_FRONTEND )); then
    detail "Web UI:    (cd web_demo/frontend && $NPM run dev -- --hostname 127.0.0.1)"
    detail "Docs:      http://127.0.0.1:3000   API docs: http://127.0.0.1:8000/docs"
    if (( WITH_PLAYWRIGHT )); then
      detail "E2E:       (cd web_demo/frontend && $NPM run test:e2e)"
    fi
  fi
  printf '\n'
}

# ---------------------------------------------------------------- main

if (( ! QUIET )); then
  printf '%sTabFlow setup %s%s\n' "$C_BOLD" "$SCRIPT_VERSION" "$C_RESET"
  log "${C_DIM}repository: $ROOT${C_RESET}"
fi

if (( DRY_RUN )); then
  warn "dry-run: no files will be created, changed, or removed"
fi

step "Checking your toolchain"
check_toolchain

if (( DO_CHECK )); then
  if (( ! QUIET )); then printf '\n'; fi
  if count_failures; then
    ok "all required tools are available"
    exit 0
  fi
  die "$FAILURES check(s) failed"
fi

if (( FAILURES > 0 )); then
  die "fix the problems above, or point the script at suitable tools with --python/--npm"
fi

if (( CLEAN )); then
  clean_artifacts
fi

if (( TARGET_BACKEND )); then install_backend; fi
if (( TARGET_FRONTEND )); then install_frontend; fi
if (( TARGET_BACKEND || TARGET_FRONTEND )); then write_env; fi

if (( TARGET_CLI && ! DRY_RUN && VERIFY )); then
  step "CLI smoke check"
  run "$PYTHON" main.py examples/sample1.in >/dev/null
  ok "main.py runs examples/sample1.in"
fi

summary

if (( DRY_RUN )); then
  log "${C_GREEN}Dry run complete.${C_RESET} Re-run without --dry-run to apply."
else
  log "${C_GREEN}Setup complete.${C_RESET}"
fi
