# TabFlow-Suspend

A terminal program for choosing which browser tabs to suspend. It uses an indexed binary min-heap by default. The optional Fibonacci heap runs the same command processor. A browser demo in `web_demo/` visualizes the same session logic with a Next.js frontend and a FastAPI backend.

# web screen shot

<img src="web_screenshot.png" alt="Login screen">


## Ways to run the project

| Setup | What you need | What you get |
| --- | --- | --- |
| Command-line only | Python 3.10+ | The full simulator; no installation steps and no third-party packages |
| Web demo (development) | Python 3.11+, Node.js 22+ | Hot-reloading browser workspace backed by the Python simulator |
| Web demo (production build) | Python 3.11+, Node.js 22+ | An optimized Next.js build served by `next start` |

The CLI and the web demo are independent. The demo uses the indexed binary heap; the CLI supports both heap implementations.

### Prerequisites

- Python 3.10 or newer to run `main.py`.
- Python 3.11 or newer to run the demo API.
- Node.js 22 or newer (with npm) to run the demo frontend.
- No database, Docker, or external services are required. The API keeps sessions in its own memory.

## Run the command-line app

Requires Python 3.10+; no third-party packages are needed.

```sh
python3 main.py
python3 main.py examples/sample1.in
python3 main.py --heap fibonacci < examples/sample2.in
```

Enter one command per line. `END` prints the session-ending message; EOF exits quietly. Both PDF examples are in `examples/` with their expected output.

| Command | Behavior |
| --- | --- |
| `FORMULA <expression>` | Accept one scoring formula before opening any tabs. Print preorder, fully parenthesized inorder, and postorder. |
| `OPEN <id> parent=<p> visits=<v> idle=<m>` | Open a tab with a new positive integer ID. Use `0` for no parent; any other parent must be active. Visits and idle must be nonnegative. |
| `CLOSE <id>` | Delete an active or suspended tab. Its direct children become roots. A successfully opened ID cannot be reused. |
| `BOOST <id> <points>` | Add signed points to an active tab's bonus. |
| `IDLE <m>` | Advance every active tab's idle time by a nonnegative number of minutes. If any result is invalid, the entire command is rolled back. |
| `SUSPEND <k>` | Up to `k` times, suspend the eligible tab with the smallest `(score, id)`. A tab is eligible when it is active and has no active children. |
| `LIST` | Show active and suspended tabs in ascending ID order. |
| `END` | End the session. |

Formulas use `visits`, `idle`, decimal or integer literals, `+ - * / ^`, unary minus, and parentheses. `^` associates to the right, while other binary operators associate to the left. For an unambiguous negative base, use parentheses, as in `(-visits) ^ 2`. Numeric calculations use finite real floating-point numbers. Only output scores are rounded; heap comparisons use the computed values. Errors start with `Error:` and leave session state unchanged. Formula syntax errors include a 1-based position within the expression.

## Run the web app

`web_demo/` contains two processes that must run at the same time:

- `web_demo/backend/` — a FastAPI server that owns sessions and executes the same `tabflow.session.Session` logic as the CLI.
- `web_demo/frontend/` — a Next.js app that renders the dependency graph, the binary heap, tab details, formula traversals, and a command console.

The frontend calls its own `/api/sessions*` paths, and Next.js rewrites those requests to the FastAPI origin. End users therefore need only the frontend address; the backend port can stay internal.

### 1. Install and start the backend

Run these commands from the repository root. They create an isolated virtual environment and install the three pinned backend packages.

```sh
python3 -m venv web_demo/backend/.venv
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements.txt
web_demo/backend/.venv/bin/python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

On Windows, the interpreter lives at `web_demo\backend\.venv\Scripts\python.exe`. Alternatively, activate the environment first and then use plain `python`:

```sh
# macOS / Linux
source web_demo/backend/.venv/bin/activate

# Windows (PowerShell)
web_demo\backend\.venv\Scripts\Activate.ps1

python -m pip install -r web_demo/backend/requirements.txt
python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

Leave this terminal running. Check the backend at <http://127.0.0.1:8000/docs>; it serves interactive OpenAPI documentation. A request to `/api/sessions` with `POST` should return `201`, not a connection error.

Use one Uvicorn worker. Sessions are stored in process memory, so multiple workers or a restart would give different clients different state.

### 2. Install and start the frontend

Open a second terminal and run:

```sh
cd web_demo/frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

`npm ci` installs the exact dependency versions from `package-lock.json` and requires Node.js 22 or newer. By default, Next.js serves on <http://127.0.0.1:3000>.

Open that address and click **New session**. The demo begins without a formula, so set one before opening tabs. You can type commands into the console or use the command forms:

```text
FORMULA visits * 3 - idle
OPEN 1 parent=0 visits=1 idle=20
OPEN 2 parent=1 visits=3 idle=4
SUSPEND 1
```

T1 starts with a lower score, but cannot enter the heap while T2 is active. Suspending T2 keeps the parent link and immediately makes T1 eligible. Click T1 in the graph, priority queue, or graph picker to inspect the state recorded by Python.

### 3. Point the frontend at another backend address

If FastAPI does not run on `http://127.0.0.1:8000`, configure the frontend before starting it:

```sh
cd web_demo/frontend
cp .env.example .env.local
```

Edit `.env.local`:

```dotenv
TABFLOW_API_ORIGIN=http://127.0.0.1:9000
```

Then restart `npm run dev`. The value must be a complete HTTP or HTTPS origin with no credentials, path, query string, or fragment. When it is omitted, the frontend falls back to `http://127.0.0.1:8000`. `next.config.ts` reads the variable when the config loads, so changing `.env.local` requires restarting the dev server (and rebuilding a production build).

### 4. Build and serve a production version (optional)

```sh
cd web_demo/frontend
npm run build
npm run start -- --hostname 127.0.0.1
```

Set `TABFLOW_API_ORIGIN` in `.env.local` (or the process environment) before both `npm run build` and `npm run start`, because the rewrite targets are compiled into the build. The production server also listens on port 3000 by default; pass `--port <number>` to change it.

### Frontend scripts

Run these from `web_demo/frontend`:

| Script | Purpose |
| --- | --- |
| `npm run dev` | Start the Next.js development server with hot reload |
| `npm run build` | Create an optimized production build |
| `npm run start` | Serve the production build |
| `npm run lint` | Run ESLint |
| `npm run typecheck` | Generate Next.js types and run the TypeScript compiler without emitting files |
| `npm run test:e2e` | Run the Playwright browser tests |

### Using the workspace

- **Dependency graph** — one node per active or suspended tab, with edges from parent to child. Dagre computes the layout; React Flow provides selection, zoom, and pan. A suspended child keeps its edge but no longer blocks its parent.
- **Priority queue** — the actual indexed binary heap array, with the minimum at index 0. Only eligible tabs appear.
- **Command console** — the literal command strings sent to Python, the returned output lines, and errors. Press <kbd>Enter</kbd> to run and <kbd>↑</kbd>/<kbd>↓</kbd> to recall earlier commands.
- **Command controls** — forms for `FORMULA`, `OPEN`, `BOOST`, `IDLE`, `SUSPEND`, `CLOSE`, plus `LIST` and `END`.
- **Tab details** — parent, visits, idle minutes, bonus, base and final score, active children, and eligibility. Selected tabs can be boosted or closed.
- **Formula inspector** — the accepted formula and its preorder, inorder, and postorder traversals.

Each click on **New session** creates an independent session. Reloading the page opens a fresh workspace rather than reconnecting to the previous one.

### API endpoints

| Request | Response |
| --- | --- |
| `POST /api/sessions` | `201` with `{ session_id, state }` |
| `GET /api/sessions/{session_id}/state` | `200` with the current snapshot |
| `POST /api/sessions/{session_id}/commands` | Body `{ "command": "LIST" }`; `200` with `{ output, state }` |

Tab IDs are decimal strings, so JavaScript can display IDs above its safe integer limit without rounding. A root tab has `parent_id: null`, and `score_display` uses the same rounding and formatting as the CLI.

Simulator command errors return `200` with an `Error:` line and unchanged state. Invalid request bodies return `422`. A command after `END` returns `409`, while the ended state stays readable. An unknown or expired session returns `404`. At capacity the API returns `503`, and after 1,000 commands in one session it returns `429`. Responses are sent with `Cache-Control: no-store`.

### Session behavior and limits

**Short answer:** a session expires 30 minutes after its last use — an idle timeout, not a fixed lifetime from creation — and any request to it resets that clock.

- Sessions live in the API process. Restarting Uvicorn clears all of them.
- A session expires after 30 minutes without use and is removed lazily on the next request.
- The server accepts at most 100 live sessions; create a new session to continue after reaching a limit.
- Each session accepts at most 1,000 commands.
- Commands for the same session are serialized by a per-session lock.

### Verify the web app

Install the test-only dependency and run the backend tests from the repository root:

```sh
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements-test.txt
web_demo/backend/.venv/bin/python -m unittest -v web_demo.backend.test_api
```

From `web_demo/frontend`, check the frontend:

```sh
npm run lint
npm run typecheck
npm run build
```

For the end-to-end tests, keep FastAPI running and start the production frontend with `npm run start -- --hostname 127.0.0.1`. Install the test browser once, then run the suite:

```sh
npx playwright install chromium
npm run test:e2e
```

Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to reuse an existing Chromium binary, or `PLAYWRIGHT_BASE_URL` to test another frontend address.

### Troubleshooting

- **“Cannot reach the Python API”** — confirm Uvicorn is running on the configured port and that `TABFLOW_API_ORIGIN` matches it. Restart the Next.js dev server after changing `.env.local`.
- **The session expired or disappeared** — the 30-minute idle timeout elapsed or the API restarted. Click **New session**.
- **“The server is at capacity”** — 100 sessions already exist. Wait for one to expire or restart the API.
- **“This session has reached its command limit”** — start a new session; the limit is 1,000 commands.
- **The UI asks you to refresh state** — the outcome of the last command is unknown (for example, a lost response). Click **Refresh state**; the demo never retries a command automatically.
- **Port already in use** — change `--port` for Uvicorn and set `TABFLOW_API_ORIGIN` accordingly, or pass `--port` to `next dev` / `next start`.

## Design and complexity

- **Expression tree** (`tabflow/expression.py`): the parser uses separate operator and subtree stacks, reducing each operator to a tree node. Traversals and score evaluation use explicit stacks, so deeply nested input does not require Python recursion. Parsing, printing the traversals, and one evaluation each take linear time in their input or tree size.
- **Tab relationships** (`tabflow/tabs.py`, `tabflow/session.py`): tabs link their direct children and count only active ones. Opening the first active child removes its parent from the heap. Closing or suspending the last active child makes the parent eligible immediately. Closing also unlinks the tab's direct children in time proportional to their number. A separate-chaining table gives expected constant-time ID lookup and retains closed IDs without retaining closed tabs.
- **Indexed binary heap** (`tabflow/heaps.py`): each heap member stores its array index, which is updated on swaps and moves. Removal and key changes need no search inside the heap and cost `O(log h)` for `h` eligible tabs. `IDLE` stages scores for all active tabs before changing anything, then rebuilds the heap in `O(h)` with bottom-up heapify.
- **Fibonacci heap** (`tabflow/heaps.py`): a tab stores a handle to its node. Insertion and decrease-key take amortized `O(1)`; extraction, arbitrary deletion and score increases take amortized `O(log h)`. A key increase deletes and reinserts the node. The heap uses circular lists, degree consolidation and cascading cuts.

The heap only stores currently eligible tabs, so suspension never needs to scan or set aside blocked tabs. A suspended child's score and idle time stay frozen; the parent link still exists until either end of the relationship is closed.

## Benchmark and submission

```sh
python3 benchmark.py --commands 12000 --repeats 5 --seed 42
python3 package_submission.py FirstnameLastname StudentNumber
```

See [BENCHMARK.md](BENCHMARK.md) for measured results and analysis. The second command creates `DSAProject2_FirstnameLastname_StudentNumber.zip` using your actual name and student number. Submit that ZIP on Quera.

The packaging script uses an explicit allowlist and excludes `web_demo/`, so the browser demo and its dependencies are never added to the submission archive.
