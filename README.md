# TabFlow-Suspend

A terminal program for choosing which browser tabs to suspend, plus a browser lab that visualizes the same logic.

Tabs form a parent/child tree. A tab may only be suspended when it has no active children, so a parent is blocked from suspension until its last active child is gone. Each tab has a score derived from a user-supplied formula of `visits` and `idle` minutes, and suspension always takes the eligible tab with the smallest `(score, id)`. That frontier is kept in a min priority queue: an indexed binary heap by default, or a Fibonacci heap selected with `--heap fibonacci`.

`web_demo/` runs the identical simulator in a FastAPI backend and renders the dependency graph, the raw heap array, tab records, and formula traversals in a Next.js frontend.

<img src="web_screenshot.png" alt="The TabFlow Suspend workspace with the dependency graph, priority queue, command console, and tab details">

## Table of contents

- [Quick start](#quick-start)
- [Requirements](#requirements)
- [Project structure](#project-structure)
- [Installation](#installation)
  - [Automated setup](#automated-setup)
  - [setup.sh reference](#setupsh-reference)
  - [Manual installation](#manual-installation)
- [Platform release packages](#platform-release-packages)
- [Command-line app](#command-line-app)
  - [Commands](#commands)
  - [Formula language](#formula-language)
  - [Output format](#output-format)
  - [Worked example](#worked-example)
- [Simulator model](#simulator-model)
- [Web app](#web-app)
  - [Architecture](#architecture)
  - [Running the web app](#running-the-web-app)
  - [Workspace panels](#workspace-panels)
  - [HTTP API](#http-api)
  - [Limits and failures](#limits-and-failures)
- [Testing](#testing)
- [Benchmark](#benchmark)
- [Troubleshooting](#troubleshooting)
- [Complexity reference](#complexity-reference)
- [License](#license)

## Quick start

Run the command-line simulator with nothing installed but Python:

```sh
python3 main.py examples/sample1.in
```

Install and run everything else with the setup script:

```sh
# first terminal: install everything, then start the API
./setup.sh --web --dev
web_demo/backend/.venv/bin/python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

```sh
# second terminal: start the UI
cd web_demo/frontend
npm run dev -- --hostname 127.0.0.1
```

Then open <http://127.0.0.1:3000>, click **New session**, and run:

```text
FORMULA visits * 3 - idle
OPEN 1 parent=0 visits=1 idle=20
OPEN 2 parent=1 visits=3 idle=4
SUSPEND 1
```

`T1` has the lower score but cannot enter the heap while `T2` is active. Suspending `T2` keeps the parent link and makes `T1` eligible, so it is the tab that gets suspended.

## Requirements

| Part | Needs |
| --- | --- |
| Command-line app | Python 3.10+; standard library only |
| Web API | Python 3.11+; `fastapi`, `pydantic`, `uvicorn` inside a venv |
| Web frontend | Node.js 22+ with npm |
| Native desktop shell | Rust/Cargo, WebKitGTK 4.1, GTK 3, librsvg, pkgconf |
| Tests | `httpx` for the API tests, Chromium for the Playwright tests |

No database, Docker, or external service is involved. The API holds sessions in its own memory.

## Project structure

```text
TabFlow-Suspend/
├── main.py                    # thin CLI launcher: runs tabflow.cli.main()
├── pyproject.toml             # Python package metadata and tabflow-suspend console script
├── flake.nix                  # Nix flake package and app for Linux and macOS
├── debian/                    # Debian packaging metadata
├── desktop/                   # Tauri native desktop shell
│   ├── static/index.html      # fallback embedded frontend placeholder
│   └── src-tauri/             # Rust Tauri app, configuration, icons, and Cargo.lock
├── packaging/
│   ├── arch/PKGBUILD          # Arch Linux package recipe and desktop-entry install hook
│   ├── fedora/                # Fedora RPM spec
│   ├── windows/               # PyInstaller build and Inno Setup installer script
│   ├── macos/build.sh         # PyInstaller .pkg and .dmg builder
│   ├── tabflow-suspend.desktop # Linux desktop entry for the native desktop app
│   ├── tabflow-suspend.svg    # application icon
│   ├── launcher.sh            # shared Linux CLI launcher
│   └── launcher-gui.sh        # shared Linux local server GUI launcher
├── .github/workflows/         # release workflow: tests, packages, GitHub Release
├── tabflow/
│   ├── cli.py                 # argument parsing, stdin/file loop, exit codes
│   ├── gui.py                 # local static workspace server and browser launcher used by the Tauri shell
│   ├── expression.py          # formula tokenizer, parser, expression tree, traversals, evaluation
│   ├── heaps.py               # indexed binary min-heap and Fibonacci heap
│   ├── session.py             # command parsing, validation, session state, snapshot()
│   └── tabs.py                # Tab record, child links, used-ID registry
├── examples/
│   ├── sample1.in/.out        # build-up, boosts, idle, suspension, EOF
│   └── sample2.in/.out        # unary minus, division, power, closing a parent
├── benchmark.py               # deterministic workloads; checks both heaps agree, then times them
├── BENCHMARK.md               # methodology, measured results, analysis
├── setup.sh                   # installer for the CLI check, API venv, and frontend packages
├── web_screenshot.png         # screenshot used by this README
├── SKILL.md                   # project copy of the git-authoring agent skill
└── web_demo/
    ├── README.md               # shorter tour of the demo and its architecture
    ├── backend/
    │   ├── app.py              # FastAPI routes, lifespan, no-store middleware, error handlers
    │   ├── schemas.py          # request/response models
    │   ├── sessions.py         # session directory: TTL, capacity, per-session locks
    │   ├── test_api.py         # unittest suite over ASGI with httpx
    │   ├── requirements.txt    # fastapi, pydantic, uvicorn (pinned)
    │   └── requirements-test.txt
    └── frontend/
        ├── app/                 # layout, page, global styles, error boundary
        ├── components/          # workspace, dependency graph, console/forms, inspectors, ui/
        ├── hooks/use-session.ts # session lifecycle, history, refresh-required state
        ├── lib/api.ts           # fetch wrapper, timeouts, error messages, schema checks
        ├── types/session.ts     # zod schemas mirroring the API snapshot
        ├── e2e/                 # Playwright journeys
        ├── next.config.ts       # API origin validation and /api/sessions rewrites
        ├── playwright.config.ts # browser settings, base URL, executable override
        └── package.json         # scripts, pinned dependencies, Node engine
```

## Installation

Nothing needs to be installed for the command line. The web demo needs a Python virtual environment and npm packages; `setup.sh` does both, or you can run the commands yourself.

### Automated setup

```sh
./setup.sh --help
./setup.sh                     # CLI check + backend venv + frontend packages
./setup.sh --check             # report toolchain readiness, install nothing
./setup.sh --web --dev         # API and UI, plus the backend test dependency
```

The script locates the repository from its own path, so it can be run from any directory, and it needs only Bash (Git Bash or WSL on Windows). Before installing anything it verifies the Python interpreter, and for frontend work Node.js and npm, failing with a non-zero exit status if a required tool is missing or too old.

What it does, in order:

1. Resolves targets (`--all` by default) and validates the options.
2. Checks the toolchain and prints one line per tool with the detected version.
3. Optionally removes generated artifacts (`--clean`).
4. Creates the venv if needed and installs the pinned backend requirements; then the test requirements when `--dev` is given.
5. Installs frontend packages with `npm ci` or `npm install` according to `--install-mode`.
6. For backend and/or frontend targets, creates `web_demo/frontend/.env.local` from `.env.example` when absent, or writes `TABFLOW_API_ORIGIN` when `--api-origin` is given.
7. For `--cli`, runs `main.py examples/sample1.in` as a smoke check.
8. Prints the commands to start each selected part.

The script never activates the venv; it calls the interpreter inside it, so your shell environment is unchanged.

### setup.sh reference

Targets:

| Option | Installs or checks |
| --- | --- |
| `--all` | Everything below (the default when no target is given) |
| `--cli` | Only checks the Python interpreter that will run `main.py` |
| `--backend` | Creates the venv and installs `web_demo/backend/requirements.txt` |
| `--frontend` | Installs the Next.js packages in `web_demo/frontend` |
| `--web` | Backend plus frontend, without the CLI check |

Python and the backend:

| Option | Meaning |
| --- | --- |
| `--python CMD` | Interpreter used to create the venv (default `python3`, or `$TABFLOW_PYTHON`) |
| `--python-min VER` | Minimum interpreter version (default `$TABFLOW_PYTHON_MIN` or `3.10`; use `--python-min 3.11` to enforce the API floor) |
| `--venv DIR` | Venv location (default `web_demo/backend/.venv`); relative paths resolve against the repository root |
| `--no-venv` | Install into `--python` itself instead of a venv; warns when that is not already an environment |
| `--system-site-packages` | Create the venv with access to globally installed packages |
| `--dev`, `--test` | Also install `requirements-test.txt` (`httpx`) |
| `--upgrade` | Pass `--upgrade` to pip so pinned versions are reinstalled |
| `--upgrade-pip` | Update pip inside the environment first |
| `--pip-args "ARGS"` | Extra arguments for every pip call |
| `--pip-index URL` | Shorthand for `--pip-args "--index-url URL"` |
| `--offline` | Shorthand for `--pip-args "--no-index"`, for a warm pip cache |

Node.js and the frontend:

| Option | Meaning |
| --- | --- |
| `--npm CMD` | npm-compatible command to use (default `npm`, or `$TABFLOW_NPM`) |
| `--node-min VER` | Minimum Node.js version (default `$TABFLOW_NODE_MIN` or `22`) |
| `--install-mode MODE` | `auto` (default), `ci`, `install`, or `none` |
| `--omit-dev` | Skip devDependencies; disables lint, typecheck, and Playwright |
| `--npm-args "ARGS"` | Extra arguments for every npm call |
| `--playwright` | Also download the Chromium build used by the e2e tests (frontend target only) |

Configuration:

| Option | Meaning |
| --- | --- |
| `--api-origin URL` | Write `TABFLOW_API_ORIGIN=URL` into `web_demo/frontend/.env.local` (frontend target only) |
| `--no-env` | Leave `.env.local` untouched |

Behaviour:

| Option | Meaning |
| --- | --- |
| `--check` | Print the toolchain report and exit; installs nothing, exits `1` if a check fails |
| `--dry-run` | Print every command that would run; creates, changes, and removes nothing |
| `--force` | Recreate the venv and `node_modules` from scratch |
| `--clean` | Remove the venv, `node_modules`, `.next`, Playwright output, `tsconfig.tsbuildinfo`, and `__pycache__` first |
| `--no-verify` | Skip the post-install import, layout, and CLI checks |
| `--quiet` | Print only warnings and errors |
| `--verbose` | Echo each command before running it |
| `-h`, `--help`, `--version` | Usage text and script version |

Every value option also accepts the `--option=value` form, and these environment variables act as defaults: `TABFLOW_PYTHON`, `TABFLOW_VENV`, `TABFLOW_NPM`, `TABFLOW_API_ORIGIN`, `TABFLOW_PYTHON_MIN`, `TABFLOW_NODE_MIN`, `TABFLOW_INSTALL_MODE`. `NO_COLOR` disables colour.

`--install-mode auto` uses `npm ci` when `node_modules` is absent, so the first install is reproducible from `package-lock.json` (falling back to `npm install` when there is no lockfile), and `npm install` when `node_modules` already exists, so re-running is incremental rather than a full re-download. Force a specific mode or start fresh with `--force`.

Examples:

```sh
./setup.sh --check
./setup.sh --web --dev --playwright
./setup.sh --frontend --install-mode ci
./setup.sh --backend --venv ~/.venvs/tabflow --python python3.12
./setup.sh --all --dry-run                  # inspect the full plan
./setup.sh --clean --all                    # wipe generated state, then reinstall
./setup.sh --api-origin http://127.0.0.1:9000 --web
```

### Manual installation

The command-line app has no installation step.

For the API, create the venv and install the pinned packages:

```sh
python3 -m venv web_demo/backend/.venv
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements.txt
web_demo/backend/.venv/bin/python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

On Windows the interpreter is `web_demo\backend\.venv\Scripts\python.exe`. Activating the environment first and then using plain `python` works too:

```sh
# macOS / Linux
source web_demo/backend/.venv/bin/activate

# Windows (PowerShell)
web_demo\backend\.venv\Scripts\Activate.ps1
```

For the frontend:

```sh
cd web_demo/frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

`npm ci` installs the exact versions from `package-lock.json`. Next.js serves on <http://127.0.0.1:3000> by default.

## Platform release packages

Release `v1.0.4` is prepared for Arch Linux, Fedora, Debian, Nix, Windows, and macOS. Every platform package installs the command-line app as `tabflow-suspend`. Arch, Fedora, and Debian install the application bundle under `/opt/tabflow-suspend` and expose `tabflow-suspend`, `tabflow-suspend-gui`, and `tabflow-suspend-desktop` through symlinks in `/usr/bin`. The Linux packages include a native Tauri desktop app: the desktop entry starts the Tauri window, which launches the local `tabflow-suspend-gui` server and loads the workspace inside a native WebKit window instead of a browser tab. The Arch package copies the desktop entry into the installing user's `~/.local/share/applications` directory. The source archive keeps the complete repository, including the web demo and `desktop/` Tauri shell.

| Platform | Package source | Output |
| --- | --- | --- |
| Arch Linux | `packaging/arch/PKGBUILD` | `tabflow-suspend-<version>-1-x86_64.pkg.tar.zst` |
| Fedora | `packaging/fedora/tabflow-suspend.spec` | `tabflow-suspend-<version>-1.fc*.x86_64.rpm` |
| Debian / Ubuntu | `debian/`, built with `dpkg-buildpackage -us -uc -b` | `tabflow-suspend_<version>_amd64.deb` |
| Nix | `flake.nix` | `nix build .#default` or `nix run github:AradPilevarJavid/Tabflow-Suspend/v<version>` |
| Windows | `packaging/windows/build.ps1` and `tabflow-suspend.iss` | `TabFlow-Suspend-<version>-setup.exe` |
| macOS | `packaging/macos/build.sh` | `TabFlow-Suspend-<version>-macos-<arch>.pkg` and `.dmg` |

Build and install locally with the native tools:

```sh
# Build the static web workspace used by the Linux GUI packages
(cd web_demo/frontend && npm ci && npm run build:static)

# Build the native Tauri shell (Rust, webkit2gtk-4.1, gtk3, librsvg, pkgconf required)
cargo build --release --locked --manifest-path desktop/src-tauri/Cargo.toml

# Source archive used by the Arch and Fedora recipes
mkdir -p dist
git archive --format=tar.gz --prefix=tabflow-suspend-1.0.4/ \
  -o dist/tabflow-suspend-1.0.4.tar.gz HEAD
# For a local package, also copy web_demo/frontend/out into that extracted tree before repacking.

# Debian / Ubuntu (from the repository root)
sudo apt-get install build-essential debhelper fakeroot cargo rustc pkg-config \
  libwebkit2gtk-4.1-dev libgtk-3-dev librsvg2-dev
dpkg-buildpackage -us -uc -b
sudo apt install ../tabflow-suspend_1.0.4_amd64.deb

# Arch Linux (installs Rust/Cargo build dependencies through makepkg;
# the package installs the application bundle under /opt/tabflow-suspend)
cp dist/tabflow-suspend-1.0.4.tar.gz packaging/arch/
(cd packaging/arch && makepkg -si)

# Fedora
mkdir -p ~/rpmbuild/SOURCES
cp dist/tabflow-suspend-1.0.4.tar.gz ~/rpmbuild/SOURCES/
rpmbuild -ba packaging/fedora/tabflow-suspend.spec

# Nix
nix build .#default
./result/bin/tabflow-suspend --help
./result/bin/tabflow-suspend-desktop

# Windows (from a Developer PowerShell with Python, PyInstaller, and Inno Setup 6)
python -m pip install pyinstaller
./packaging/windows/build.ps1 -Version 1.0.4

# macOS (with Python 3 and Xcode command-line tools)
python3 -m pip install pyinstaller
./packaging/macos/build.sh 1.0.4
```

The release workflow in `.github/workflows/release.yml` runs fixture, backend, frontend, benchmark, and Playwright checks, builds every package, and publishes the assets when a `v*` tag is pushed. It can also be run manually with `workflow_dispatch` for a build-only dry run.

The Python package can also be installed directly with `python3 -m pip install .`, which provides the same `tabflow-suspend` command.

## Command-line app

```text
python3 main.py [--heap binary|fibonacci] [FILE]
```

- Without `FILE`, commands are read from standard input, one command per line. Prompts are not printed, so piped input and interactive typing behave the same way.
- With `FILE`, input is read as UTF-8 (a leading BOM is tolerated).
- `--heap` selects the priority queue; `binary` is the default.
- Output is written as each command is processed and flushed per line.
- Reading stops after `END`; lines after it are ignored.
- Exit status is `0` on success, `130` on Ctrl-C, and `1` when the file cannot be opened or decoded (the message goes to standard error).

```sh
python3 main.py                     # interactive
python3 main.py examples/sample1.in # from a file
python3 main.py --heap fibonacci < examples/sample2.in

# after installing a platform package or `pip install .`
tabflow-suspend examples/sample1.in
```

Commands are case-sensitive, and blank lines produce no output.

### Commands

| Command | Argument rules | Output |
| --- | --- | --- |
| `FORMULA <expression>` | Exactly once per session, before the first `OPEN` | `Formula accepted.` and the three traversals |
| `OPEN <id> parent=<p> visits=<v> idle=<m>` | `id` positive integer, unused so far; `p` nonnegative integer, `0` for a root or an active tab's ID; `v` and `m` nonnegative finite numbers | `Opened T<id> (score <score>)` |
| `CLOSE <id>` | An existing active or suspended tab | `Closed T<id>` |
| `BOOST <id> <points>` | Existing **active** tab; `points` is a signed finite number | `Boosted T<id>: score <old> -> <new>` |
| `IDLE <minutes>` | Nonnegative finite number; applied to every active tab | `Idle time advanced by <minutes> minutes` |
| `SUSPEND <k>` | Positive integer count | One `Suspend i: T<id> (score <score>)` line per tab |
| `LIST` | No arguments | One `Active:` line and one `Suspended:` line |
| `END` | No arguments | `Session ended.` |

Details that matter in practice:

- **`FORMULA`** stores the expression and prints its preorder, fully parenthesized inorder, and postorder traversal. It cannot be changed afterwards, and `OPEN` is rejected until it has been set.
- **`OPEN`** evaluates the formula immediately for the given visits and idle minutes. The field order is fixed: `parent=`, then `visits=`, then `idle=`. A new tab is always active, starts with a zero bonus, and receives the same value for its base and final score. If the parent was in the heap (no active children), it leaves the heap, because it now has an active child.
- **`CLOSE`** works on active and suspended tabs. Its direct children become roots, keeping their scores. Closed IDs are remembered and cannot be reused, but the tab itself is discarded.
- **`BOOST`** adjusts the bonus, not the base score, so later `IDLE` commands apply the bonus on top of the re-evaluated base. Suspended tabs cannot be boosted. The result must stay finite.
- **`IDLE`** adds minutes to every active tab and re-evaluates the formula. All new values are staged first; if any tab would overflow or produce an invalid result, the whole command fails (mentioning the tab) and no state changes. Suspended tabs are frozen and keep their idle time and score.
- **`SUSPEND <k>`** performs up to `k` suspensions, each time removing the heap minimum. Suspending a tab clears its active flag (so it no longer blocks its parent) but keeps the parent link. If that leaves the parent with no active children, the parent enters the heap immediately. When the heap runs dry the output ends with `No more active tabs` and the command stops early.
- **`LIST`** sorts by numeric ID, so `T10` comes after `T9`. The active line uses ` | ` separators and shows `parent=0` for roots; the suspended line is a comma-separated list of IDs.

Any rejected command produces a single `Error: <message>` line and leaves the state unchanged. That covers unknown commands, wrong argument counts, malformed fields, a reused ID, a missing or inactive parent, a suspended tab in `BOOST`, and possible values that are not finite.

### Formula language

A formula combines the variables `visits` and `idle` with literals and operators:

| Element | Accepted |
| --- | --- |
| Variables | `visits`, `idle` |
| Literals | `12`, `3.`, `.5`, `0.75` — plain decimal notation, no exponent form, no sign |
| Binary operators | `+`, `-`, `*`, `/`, `^` |
| Unary minus | `-x`, including inside parentheses |
| Grouping | `(`, `)` |

Precedence, from tightest to loosest: `^`, unary minus, `*` and `/`, then `+` and `-`. `^` is right-associative (`2^3^2` is `2^(3^2)`); the other binary operators are left-associative. Because `^` binds tighter than unary minus, `-visits ^ 2` means `-(visits ^ 2)`; write `(-visits) ^ 2` for a negative base.

Examples:

```text
FORMULA visits * 3 - idle
FORMULA -(idle / 10) + (visits ^ 2) - 1
FORMULA (visits + 1) / (idle + 2)
FORMULA 42
```

Three traversal strings are printed for the parsed tree. A binary node appears as `(left operator right)`, a unary minus as `(-operand)`, and variables and literals as written:

```text
Formula accepted.
  preorder : - * visits 3 idle
  inorder : ((visits * 3) - idle)
  postorder: visits 3 * idle -
```

Syntax errors report a one-based position inside the expression, for example `Error: expected an operand, found ')' at position 12`. Evaluation errors are reported when a score is computed: `division by zero`, `zero cannot be raised to a negative power`, `exponentiation has no real result`, and out-of-range intermediate or final values. All arithmetic uses finite real floating-point numbers, and heap comparisons use the exact computed values rather than the rounded display strings.

### Output format

Scores are formatted with two decimals, trailing `.00` is removed, and `-0.00` becomes `0`. The same `score_display` formatting is sent to the web frontend.

```text
Opened T5 (score 13)
Suspend 1: T2 (score -5)
Active:    T1 score=-27 parent=0 | T2 score=-5 parent=1
Suspended: T1, T2
```

### Worked example

`examples/sample1.in`:

```text
FORMULA visits * 3 - idle
LIST
OPEN 1 parent=0 visits=1 idle=20
OPEN 2 parent=1 visits=3 idle=4
OPEN 3 parent=0 visits=2 idle=30
OPEN 4 parent=0 visits=4 idle=10
CLOSE 4
CLOSE 3
OPEN 5 parent=0 visits=1 idle=40
BOOST 5 50
IDLE 10
LIST
SUSPEND 2
LIST
OPEN 6 parent=5 visits=2 idle=1
SUSPEND 5
END
```

The expected output is in `examples/sample1.out`. Reading it alongside the rules above shows the whole model: `T2` blocks `T1`, closing tabs makes their children roots, the boost changes the order, `IDLE` re-evaluates every active tab, and later `SUSPEND` calls drain the heap until it is empty.

`examples/sample2.in` covers unary minus, division, exponentiation, and closing a parent that had active children. Both fixtures produce identical output with `--heap binary` and `--heap fibonacci`.

## Simulator model

`tabflow.session.Session` owns all state:

- `_active` and `_suspended` are lists of `Tab` objects, removed by swapping in the last element, so removal is constant time. Each tab remembers its index.
- The heap contains **exactly** the active tabs that have no active children. It is ordered by `(score, id)`, so equal scores fall back to the smaller ID.
- Each `Tab` stores `parent`, a doubly linked sibling list (`first_child`, `previous_sibling`, `next_sibling`), and `active_children`. Opening a first active child removes the parent from the heap; suspending or closing the last active child puts it back.
- `TabRegistry` is a separate-chaining hash table that grows geometrically (at most 0.75 load). It maps an ID to the live tab, or to `None` once the tab has been closed, which is how ID reuse is rejected without retaining dead tabs.
- `snapshot()` copies the state into plain dictionaries sorted by ID, with `score_display`, `eligible`, and the heap array in real order. It requires the binary heap; the web demo always uses that backend.

Both heaps implement the same interface: `push`, `pop_min`, `remove`, `update_score`, `rebuild`, and truthiness. The indexed binary heap keeps each tab's array position on the tab, so removal and score changes need no search; `rebuild` applies staged scores and heapifies bottom-up. The Fibonacci heap keeps a node handle on each tab, supports amortized constant-time insertion and decrease-key, implements increases as delete-and-reinsert, and uses cascading cuts. `benchmark.py` checks that both produce identical output on the same command stream.

## Web app

### Architecture

```text
command console / forms
        │  one command string (identical to CLI input)
        ▼
hooks/use-session.ts ──► lib/api.ts ──► Next.js rewrite ──► FastAPI
                                                              │
                                                 per-session lock
                                                              ▼
                                                     Session.execute()
                                                              │
                        zod-validated JSON ◄── Session.snapshot()
                                                              │
        graph · heap array · tab details · formula traversals ◄┘
```

- The backend owns validation, evaluation, dependency updates, and heap changes. The frontend never mutates a snapshot locally; it renders whatever Python returned.
- `Session.execute()` and `Session.snapshot()` run under the same per-session lock, so a response always describes a consistent state.
- Next.js rewrites three same-origin paths to the configured API origin, so the browser only needs the frontend address and the backend can stay on localhost.
- Every response is checked against the zod schemas in `types/session.ts` before rendering.

### Running the web app

Two processes must run together. From the repository root:

```sh
# terminal 1 — API
web_demo/backend/.venv/bin/python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

```sh
# terminal 2 — UI
cd web_demo/frontend
npm run dev -- --hostname 127.0.0.1
```

Check <http://127.0.0.1:8000/docs> for interactive OpenAPI documentation; `POST /api/sessions` should return `201`, not a connection error. The UI is at <http://127.0.0.1:3000>.

Use one Uvicorn worker. Sessions live in process memory, so multiple workers would give different clients different state, and a restart clears everything.

To point the frontend at another API address, create `web_demo/frontend/.env.local`:

```dotenv
TABFLOW_API_ORIGIN=http://127.0.0.1:9000
```

`next.config.ts` reads the variable when the config loads, so restart `npm run dev` after changing it. The value must be a complete `http`/`https` origin with no credentials, path, query, or fragment; anything else makes the config throw. When it is absent, `http://127.0.0.1:8000` is used.

For a production build:

```sh
cd web_demo/frontend
npm run build
npm run start -- --hostname 127.0.0.1
```

Set `TABFLOW_API_ORIGIN` before both commands, because the rewrite targets are compiled into the build. `npm run build` uses webpack.

### Workspace panels

- **Top bar** — session status (`No session`, `Connected`, `Working`, `Expired`, `Refresh required`, `Ended`) and **New session**. Each session is independent; reloading the page always starts fresh.
- **Metrics** — counts of active tabs, eligible tabs (heap size), and suspended tabs.
- **Dependency graph** — one node per tab, labelled with status (`Eligible`, `Blocked`, `Suspended`) and score. Dagre computes the layout from the parent links; React Flow provides selection, zoom buttons, and fit-to-view. Edges to suspended children are dashed because they no longer block the parent. Layout is recomputed only when the parent topology changes, not when scores change.
- **Priority queue** — the actual binary heap array, `[0]` being the minimum. Clicking a cell selects that tab.
- **Command console** — the exact command strings sent to Python and the returned lines. <kbd>Enter</kbd> runs; <kbd>↑</kbd>/<kbd>↓</kbd> recall earlier commands. Entries with `Error:` or transport failures are highlighted.
- **Command controls** — forms for `FORMULA`, `OPEN`, `BOOST`, `IDLE`, `SUSPEND`, `CLOSE`, plus **List tabs** and **End session**. `OPEN` stays disabled until a formula exists, and `FORMULA` is disabled once one is set.
- **Tab details** — parent, visits, idle, bonus, base and final score, active children, eligibility, plus boost and close actions. On viewports narrower than 760 px it opens in a bottom sheet instead of the sidebar.
- **Formula inspector** — the accepted expression and its three traversals.

Disabled states are deliberate: while a request is in flight, after `END`, when the session has expired, and when the last command's outcome is unknown.

### HTTP API

| Request | Body | Response |
| --- | --- | --- |
| `POST /api/sessions` | none | `201` with `{ session_id, state }` |
| `GET /api/sessions/{id}/state` | none | `200` with `state` |
| `POST /api/sessions/{id}/commands` | `{ "command": "LIST" }` | `200` with `{ output, state }` |

`state` contains `formula`, `formula_set`, `traversals`, `ended`, `heap_backend`, `active_tabs`, `suspended_tabs`, and `heap`. Tab IDs are decimal strings, so JavaScript can display IDs above `Number.MAX_SAFE_INTEGER` without rounding; a root has `parent_id: null`. `heap.entries` follows the real array order.

### Limits and failures

Sessions expire after 30 idle minutes (checked lazily on the next request), the server accepts at most 100 live sessions, and each session accepts at most 1,000 commands. Command bodies must be one non-empty line of at most 4,096 characters, and unknown JSON fields are rejected. Every response carries `Cache-Control: no-store`.

| Situation | Result |
| --- | --- |
| Simulator rejects a command | `200` with an `Error:` line and unchanged state |
| Unknown or expired session | `404` |
| Command sent after `END` | `409`; the ended state stays readable |
| Malformed body | `422` with a fixed `detail` message |
| Command limit reached | `429` |
| Session capacity reached | `503` |
| Unexpected server error | `500` with a generic message |
| Response fails the client schema | client-side error: "The Python API returned an unexpected response." |

The client sends one command at a time and never retries. If the outcome is uncertain (a network failure or a `5xx`), it shows **Refresh state** and blocks further commands until the state is fetched; a `409` does the same. Requests time out after 10 seconds.

## Testing

Backend, from the repository root:

```sh
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements-test.txt
web_demo/backend/.venv/bin/python -m unittest -v web_demo.backend.test_api
```

The suite runs the ASGI app in-process with `httpx`, checks that API output matches a direct `Session`, and covers domain error rollback, session isolation, `END`, capacity, expiry, `Cache-Control`, malformed bodies, the command limit, lease pinning during expiry, and per-session serialization.

Frontend, from `web_demo/frontend`:

```sh
npm run lint
npm run typecheck
npm run build
```

End-to-end tests need a running API and a frontend (the suite defaults to `http://127.0.0.1:3000`):

```sh
cd web_demo/frontend
npx playwright install chromium     # or: ../../setup.sh --playwright
npm run test:e2e
```

`PLAYWRIGHT_BASE_URL` points the suite at another frontend, and `PLAYWRIGHT_CHROMIUM_EXECUTABLE` reuses an installed Chromium instead of downloading one. The journeys cover heap order and parent promotion, rejected ID reuse, closing a parent so its suspended child becomes a root, session isolation between browser contexts, `END` disabling input, mobile layout overflow, and the details sheet.

Regression fixtures are the two example pairs. A quick check that the CLI still matches them:

```sh
python3 main.py examples/sample1.in | diff examples/sample1.out -
python3 main.py --heap fibonacci examples/sample2.in | diff examples/sample2.out -
```

## Benchmark

```sh
python3 benchmark.py --commands 12000 --repeats 5 --seed 42
```

Each workload starts with 2,048 active root tabs plus a known minimum that is suspended before the update phase, so the first extraction consolidates the Fibonacci heap. The three workloads are `mixed` (both boost directions, `IDLE`, `OPEN`, `CLOSE`, `SUSPEND`), `decrease` (only negative boosts) and `increase` (only positive boosts); each stream ends by draining the heap and listing the state. `--commands` must be at least 10,000. Both backends receive identical input, every response is compared before timing, and any simulator error aborts the run. Timings include parsing, execution, and response construction, exclude terminal I/O, and use the median of the measured runs; run order alternates to reduce warmup bias.

Recorded results (CPython 3.14.10, Linux x86-64, seed 42, five runs per backend, all 36,000 responses identical):

| Workload (12,000 commands) | Binary (ms) | Fibonacci (ms) | Fibonacci / binary |
| --- | ---: | ---: | ---: |
| Mixed | 81.10 | 97.85 | 1.21× |
| Decrease | 44.36 | 50.76 | 1.14× |
| Increase | 44.33 | 59.58 | 1.34× |

The indexed binary heap was faster on this machine and remains the default. The gap is smallest for decreases, where Fibonacci decrease-key has the theoretical advantage but Python's node bookkeeping and the small number of levels moved by binary sift-up offset it; it is largest for increases, because the Fibonacci implementation deletes and reinserts while the indexed binary heap repairs the existing position. Sessions also include parsing and the final drain, which dilute the heap-only difference. See [BENCHMARK.md](BENCHMARK.md) for the full methodology, recurrence notes, and the Fredman–Tarjan reference. Do not copy these numbers to another machine; re-run the benchmark and record the environment with them.

## Troubleshooting

- **“Cannot reach the Python API”** — Uvicorn is not running on the configured port, or `TABFLOW_API_ORIGIN` disagrees with it. Restart the Next.js server after editing `.env.local`.
- **The session disappeared** — the 30-minute idle timeout elapsed or the API restarted. Click **New session**.
- **“The server is at capacity”** — 100 sessions already exist; wait for one to expire or restart the API.
- **“This session has reached its command limit”** — the 1,000-command cap is per session; start a new one.
- **The UI asks to refresh state** — the last command's outcome is unknown (for example a lost response). Click **Refresh state**; commands are never retried automatically.
- **Port already in use** — pass `--port` to Uvicorn and update `TABFLOW_API_ORIGIN`, or pass `--port` to `next dev` / `next start`.
- **`setup.sh` reports a missing or old tool** — it exits non-zero by design. Point it at another interpreter or npm with `--python` / `--npm`, or relax the floor with `--python-min` / `--node-min`.
- **`npm ci` fails with a lockfile error** — `package.json` and `package-lock.json` disagree, or `node_modules` is from a different version. Run `./setup.sh --force --frontend`.
- **Windows venv path** — the interpreter is `web_demo\backend\.venv\Scripts\python.exe`; `setup.sh` detects it, but `--no-venv` and manual commands need the Windows path.
- **Playwright cannot find Chromium** — run `npx playwright install chromium` once, or set `PLAYWRIGHT_CHROMIUM_EXECUTABLE`.
- **A hydration mismatch warning appears in the console** — browser extensions can rewrite the server-rendered HTML before React hydrates. Dark Reader, for example, adds `data-darkreader-*` attributes and inline styles to `<html>` and to every icon, which is reported as a mismatch. The app itself renders deterministically; disable the extension for `localhost`/`127.0.0.1` and reload. It does not occur in a clean browser profile or in production.
- **The demo only offers the binary heap** — snapshots are defined for that backend. Compare heaps with `python3 main.py --heap fibonacci` or `benchmark.py`.

## Complexity reference

Let `a` be active tabs, `h` eligible tabs in the heap, `t` nodes in the formula, `k` the requested suspensions, and `c` the length of a command line.

| Operation | Cost |
| --- | --- |
| Parse one command line | `O(c)` |
| Parse a formula and print traversals | `O(c)` |
| Evaluate a formula | `O(t)` |
| Look up a tab by ID | expected `O(1)`, load factor ≤ 0.75 |
| `OPEN` | `O(t)` for the score, plus `O(log h)` binary / amortized `O(1)` Fibonacci insertion |
| `CLOSE` | heap removal `O(log h)` binary / amortized `O(log h)` Fibonacci, plus `O(children)` |
| `BOOST` on an eligible tab | binary `O(log h)`; Fibonacci amortized `O(1)` for a decrease, amortized `O(log h)` for an increase (delete and reinsert) |
| `IDLE` | `O(a · t)` evaluation, then `O(h)` bottom-up heapify for binary, or `O(h + i log h)` for Fibonacci when `i` keys increase |
| `SUSPEND k` | `O(k log h)` |
| `LIST` | `O(n log n)` across all tabs, from sorting by ID |
| `snapshot()` | `O(n + h)`, with sorting by ID |

The heap only holds eligible tabs, so suspension never scans blocked ones, and closing or suspending a tab updates its parent's active-child count immediately.

## License

MIT — see [LICENSE](LICENSE).
