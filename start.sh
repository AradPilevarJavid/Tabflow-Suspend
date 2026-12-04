#!/usr/bin/env bash
# start.sh — run the whole TabFlow-Suspend web stack from the repository root.
#
# Starts the FastAPI backend, waits until it answers, then starts the Next.js
# frontend and waits for it, streaming both logs with [api]/[web] prefixes.
# Ctrl-C stops everything.
#
# Usage: ./start.sh [--host ADDR] [--api-port PORT] [--web-port PORT]
#                  [--api-only] [--web-only] [--open]
#
# Prerequisites: ./setup.sh --web (or --all) has already created
# web_demo/backend/.venv and installed web_demo/frontend/node_modules.
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
cd "$ROOT"

VENV_PY="$ROOT/web_demo/backend/.venv/bin/python"
FRONTEND="$ROOT/web_demo/frontend"

HOST=127.0.0.1
API_PORT=8000
WEB_PORT=3000
DO_API=1
DO_WEB=1
OPEN_UI=0

if [[ -t 1 ]]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_DIM=$'\033[2m'
  C_RED=$'\033[31m'; C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'
  C_BLUE=$'\033[34m'; C_MAGENTA=$'\033[35m'; C_CYAN=$'\033[36m'
else
  C_RESET=; C_BOLD=; C_DIM=; C_RED=; C_GREEN=; C_YELLOW=; C_BLUE=; C_MAGENTA=; C_CYAN=
fi

usage() {
  cat <<'EOF'
Start the TabFlow-Suspend web stack (FastAPI API + Next.js UI).

Usage: ./start.sh [options]

Options:
  --host ADDR        Bind address for both servers      (default 127.0.0.1)
  --api-port PORT    Port for the FastAPI backend       (default 8000)
  --web-port PORT    Port for the Next.js frontend      (default 3000)
  --api-only         Start the backend only
  --web-only         Start the frontend only
  --open             Open the UI in your default browser
  -h, --help         Show this help and exit

URLs (defaults):
  Web UI         http://127.0.0.1:3000
  Swagger docs   http://127.0.0.1:8000/docs
  ReDoc          http://127.0.0.1:8000/redoc
  OpenAPI schema http://127.0.0.1:8000/openapi.json

Press Ctrl-C to stop both servers.
EOF
}

say() { printf '%s\n' "$*"; }
note() { printf '%s==>%s %s\n' "$C_CYAN" "$C_RESET" "$*"; }
ok() { printf '%s ok %s %s\n' "$C_GREEN" "$C_RESET" "$*"; }
warn() { printf '%swarn%s %s\n' "$C_YELLOW" "$C_RESET" "$*" >&2; }
fail() { printf '%sfail%s %s\n' "$C_RED" "$C_RESET" "$*" >&2; exit 1; }

is_port() { [[ $1 =~ ^[0-9]+$ ]] && (( $1 >= 1 && $1 <= 65535 )); }

while (( $# )); do
  case $1 in
    -h|--help) usage; exit 0 ;;
    --host)
      [[ $# -ge 2 ]] || fail "--host needs a value"
      HOST=$2; shift 2 ;;
    --host=*) HOST=${1#*=}; shift ;;
    --api-port|--web-port)
      [[ $# -ge 2 ]] || fail "$1 needs a value"
      if [[ $1 == --api-port ]]; then API_PORT=$2; else WEB_PORT=$2; fi
      is_port "$2" || fail "$1 expects a port between 1 and 65535, got: $2"
      shift 2 ;;
    --api-port=*|--web-port=*)
      name=${1%%=*}; value=${1#*=}
      is_port "$value" || fail "$name expects a port between 1 and 65535, got: $value"
      if [[ $name == --api-port ]]; then API_PORT=$value; else WEB_PORT=$value; fi
      shift ;;
    --api-only) DO_API=1; DO_WEB=0; shift ;;
    --web-only) DO_API=0; DO_WEB=1; shift ;;
    --open) OPEN_UI=1; shift ;;
    *) fail "unknown option: $1 (try ./start.sh --help)" ;;
  esac
done

(( DO_API || DO_WEB )) || fail "nothing to start"
if (( DO_API && DO_WEB )) && [[ $API_PORT == "$WEB_PORT" ]]; then
  fail "the API and the UI cannot share port $API_PORT"
fi

# ------------------------------------------------------------------ preflight

PY_CHECK=$VENV_PY
if [[ ! -x $PY_CHECK ]]; then
  PY_CHECK=$(command -v python3 || true)
  [[ -n $PY_CHECK ]] || fail "python3 not found; run ./setup.sh --web first"
fi

if (( DO_API )) && [[ ! -x $VENV_PY ]]; then
  fail "missing web_demo/backend/.venv — run ./setup.sh --web (or --all) first"
fi

if (( DO_WEB )); then
  [[ -d $FRONTEND/node_modules ]] \
    || fail "missing web_demo/frontend/node_modules — run ./setup.sh --frontend (or --all) first"
  command -v npm >/dev/null 2>&1 || fail "npm not found; run ./setup.sh --frontend first"
fi

port_free() {
  "$PY_CHECK" - "$1" "$2" <<'PY'
import socket
import sys

host, port = sys.argv[1], int(sys.argv[2])
sock = socket.socket()
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
try:
    sock.bind((host, port))
except OSError:
    raise SystemExit(1)
finally:
    sock.close()
PY
}

if (( DO_API )) && ! port_free "$HOST" "$API_PORT"; then
  fail "$HOST:$API_PORT is already in use — stop that process or pick --api-port"
fi
if (( DO_WEB )) && ! port_free "$HOST" "$WEB_PORT"; then
  fail "$HOST:$WEB_PORT is already in use — stop that process or pick --web-port"
fi

http_ready() {
  "$PY_CHECK" - "$1" >/dev/null 2>&1 <<'PY'
import sys
import urllib.error
import urllib.request

try:
    with urllib.request.urlopen(sys.argv[1], timeout=2):
        pass
except urllib.error.HTTPError:
    pass
except Exception:
    raise SystemExit(1)
PY
}

# --------------------------------------------------------------- process mgmt

LOG_DIR=$(mktemp -d "${TMPDIR:-/tmp}/tabflow-stack.XXXXXX")
API_LOG="$LOG_DIR/api.log"
WEB_LOG="$LOG_DIR/web.log"
API_PID=
WEB_PID=

stop_group() {
  local pid=$1
  [[ -n $pid ]] || return 0
  kill -0 "$pid" 2>/dev/null || return 0
  kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
}

group_alive() {
  local pid=$1
  [[ -n $pid ]] && kill -0 "$pid" 2>/dev/null
}

cleanup() {
  local code=$1
  trap - EXIT INT TERM
  printf '\n'
  if group_alive "$API_PID" || group_alive "$WEB_PID"; then
    note "shutting down"
  fi
  stop_group "$API_PID"
  stop_group "$WEB_PID"
  local i
  for i in 1 2 3 4 5 6 7 8 9 10; do
    group_alive "$API_PID" || group_alive "$WEB_PID" || break
    sleep 0.3
  done
  if group_alive "$API_PID"; then kill -KILL -- "-$API_PID" 2>/dev/null || true; fi
  if group_alive "$WEB_PID"; then kill -KILL -- "-$WEB_PID" 2>/dev/null || true; fi
  wait 2>/dev/null || true
  rm -rf "$LOG_DIR"
  exit "$code"
}
trap 'cleanup 130' INT
trap 'cleanup 143' TERM
trap 'cleanup $?' EXIT

wait_http() { # url ticks label pid
  local url=$1 ticks=$2 label=$3 pid=$4 i
  for (( i = 0; i < ticks; i++ )); do
    http_ready "$url" && return 0
    if ! group_alive "$pid"; then
      printf '\n' >&2
      fail "$label exited before it became ready — see the log above"
    fi
    sleep 0.5
  done
  return 1
}

# ------------------------------------------------------------------- start up

printf '%sTabFlow-Suspend%s  dev stack\n' "$C_BOLD" "$C_RESET"
note "repository: $ROOT"

API_URL="http://$HOST:$API_PORT"
WEB_URL="http://$HOST:$WEB_PORT"

# Job control gives each server its own process group, so Ctrl-C reaches only
# this script and every child (npm -> next -> node) is stopped through the group.
set -m

if (( DO_API )); then
  note "starting the FastAPI backend on $API_URL"
  ( exec "$VENV_PY" -m uvicorn web_demo.backend.app:app \
      --host "$HOST" --port "$API_PORT" ) >"$API_LOG" 2>&1 &
  API_PID=$!
fi

if (( DO_WEB )); then
  note "starting the Next.js frontend on $WEB_URL"
  (
    cd "$FRONTEND"
    exec env TABFLOW_API_ORIGIN="$API_URL" npm run dev -- \
      --hostname "$HOST" --port "$WEB_PORT"
  ) >"$WEB_LOG" 2>&1 &
  WEB_PID=$!
fi

set +m

if (( DO_API )); then
  wait_http "$API_URL/openapi.json" 120 "the API" "$API_PID" || {
    warn "the API did not answer within 60 seconds; log follows"
    cat "$API_LOG" >&2 || true
    fail "backend failed to start"
  }
  ok "API ready        $API_URL"
fi

if (( DO_WEB )); then
  wait_http "$WEB_URL/" 240 "the frontend" "$WEB_PID" || {
    warn "the frontend did not answer within 120 seconds; log follows"
    cat "$WEB_LOG" >&2 || true
    fail "frontend failed to start"
  }
  ok "UI ready         $WEB_URL"
fi

printf '\n'
if (( DO_API )); then
  say "  ${C_BOLD}API docs${C_RESET}   $API_URL/docs      (Swagger UI)"
  say "             $API_URL/redoc     (ReDoc)"
  say "             $API_URL/openapi.json"
fi
if (( DO_WEB )); then
  say "  ${C_BOLD}Web UI${C_RESET}     $WEB_URL"
fi
say "  ${C_DIM}logs: $LOG_DIR/{api,web}.log — Ctrl-C stops everything${C_RESET}"
printf '\n'

if (( OPEN_UI && DO_WEB )); then
  if command -v xdg-open >/dev/null 2>&1; then xdg-open "$WEB_URL" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then open "$WEB_URL" >/dev/null 2>&1 || true
  else warn "no browser opener found; open $WEB_URL manually"
  fi
fi

# --------------------------------------------------------------- stream logs

API_LINES=0
WEB_LINES=0

# Prints any complete lines appended since $from, prefixed, and sets DRAINED
# to the new line count. It must not write the count to stdout: that stream is
# the terminal output.
DRAINED=0
drain() { # file label color from
  local file=$1 label=$2 color=$3 from=$4 total
  DRAINED=$from
  [[ -s $file ]] || return 0
  total=$(wc -l <"$file" 2>/dev/null || printf 0)
  total=${total//[[:space:]]/}
  [[ -n $total ]] || return 0
  if (( total > from )); then
    tail -n "+$((from + 1))" "$file" 2>/dev/null \
      | sed -e "s/^/${color}${label}${C_RESET} /" || true
    DRAINED=$total
  fi
  return 0
}

drain "$API_LOG" "[api]" "$C_BLUE" "$API_LINES"; API_LINES=$DRAINED
drain "$WEB_LOG" "[web]" "$C_MAGENTA" "$WEB_LINES"; WEB_LINES=$DRAINED

if (( DO_API && ! DO_WEB )); then
  while group_alive "$API_PID"; do
    sleep 0.3
    drain "$API_LOG" "[api]" "$C_BLUE" "$API_LINES"; API_LINES=$DRAINED
  done
  fail "the API stopped"
fi

if (( DO_WEB && ! DO_API )); then
  while group_alive "$WEB_PID"; do
    sleep 0.3
    drain "$WEB_LOG" "[web]" "$C_MAGENTA" "$WEB_LINES"; WEB_LINES=$DRAINED
  done
  fail "the frontend stopped"
fi

while group_alive "$API_PID" && group_alive "$WEB_PID"; do
  sleep 0.3
  drain "$API_LOG" "[api]" "$C_BLUE" "$API_LINES"; API_LINES=$DRAINED
  drain "$WEB_LOG" "[web]" "$C_MAGENTA" "$WEB_LINES"; WEB_LINES=$DRAINED
 done

sleep 0.3
drain "$API_LOG" "[api]" "$C_BLUE" "$API_LINES"; API_LINES=$DRAINED
drain "$WEB_LOG" "[web]" "$C_MAGENTA" "$WEB_LINES"; WEB_LINES=$DRAINED

if group_alive "$API_PID"; then
  fail "the frontend stopped; shutdown the API"
else
  fail "the API stopped; shutdown the frontend"
fi
