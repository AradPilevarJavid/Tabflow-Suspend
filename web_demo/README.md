# TabFlow Suspend — interactive lab

The browser workspace lets you run TabFlow commands and inspect the resulting dependency graph, binary heap, tab records, and formula traversals. The original Python CLI and submission ZIP work independently from the demo.

## Run locally

Use Python 3.11+ and Node.js 22+. From the repository root, start FastAPI:

```sh
python3 -m venv web_demo/backend/.venv
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements.txt
web_demo/backend/.venv/bin/python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

In a second terminal:

```sh
cd web_demo/frontend
npm ci
npm run dev -- --hostname 127.0.0.1
```

Open `http://127.0.0.1:3000` and click **New session**. In the console, run these commands one at a time (the same actions are available as forms):

```text
FORMULA visits * 3 - idle
OPEN 1 parent=0 visits=1 idle=20
OPEN 2 parent=1 visits=3 idle=4
SUSPEND 1
```

T1 starts with a lower score, but cannot enter the heap while T2 is active. Suspending T2 keeps the parent link and immediately makes T1 eligible. Click T1 to inspect the state recorded by Python.

If FastAPI uses a different address, copy `.env.example` to `.env.local` in the frontend and set `TABFLOW_API_ORIGIN` before starting or building Next.js.

## Architecture

```text
Console / command forms → typed client → Next.js rewrite → FastAPI
                                                          ↓
                                per-session lock → Python Session.execute()
                                                          ↓
Graph / details / heap / formula ← validated response ← Python Session.snapshot()
```

- Every action produces the same command string the CLI would receive. `Session.execute()` owns validation, evaluation, dependency changes, and heap updates. The API returns the original output lines and a detached snapshot from the same locked operation.
- The graph uses parent links from the snapshot. Dagre computes positions; React Flow handles the viewport and selection. Suspended children keep their links but no longer block their parents. The heap view shows the underlying array, with the minimum at index 0. The demo uses the indexed binary heap; the CLI still supports both implementations.
- Next.js forwards three same-origin paths to a configured FastAPI origin. The client validates JSON before rendering it and sends one command at a time. A failed network response can leave the command outcome unknown; the UI asks you to refresh state and never retries a command automatically.
- Each workspace creates an independent session. The server keeps sessions in memory in one process, expires them after inactivity, and clears them on restart. Reloading the page opens a fresh workspace. Select **New session** again to start over.

| API | Response |
| --- | --- |
| `POST /api/sessions` | `201 { session_id, state }` |
| `POST /api/sessions/{session_id}/commands` | Send `{ "command": "LIST" }`; receive `200 { output, state }` |
| `GET /api/sessions/{session_id}/state` | `200` snapshot |

FastAPI serves interactive documentation at `http://127.0.0.1:8000/docs`. See the [backend README](backend/README.md) for status codes and limits. Simulator errors stay in the console output; API errors cover invalid requests, expiration, ended sessions, and limits.

## Verify

From the root, install the test requirements and run `web_demo/backend/.venv/bin/python -m unittest -v web_demo.backend.test_api`. From `web_demo/frontend`, run `npm run lint`, `npm run typecheck`, and `npm run build`. With FastAPI and `npm run start -- --hostname 127.0.0.1` running, install the test browser with `npx playwright install chromium` and run `npm run test:e2e`. Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to use an existing Chromium executable.

The root `package_submission.py` uses an explicit allowlist. It includes the assignment sources and fixtures but excludes this directory, including both sets of web dependencies.

## Learning roadmap

1. **Client and server boundaries:** Trace `app/page.tsx` into the interactive workspace. Identify which component needs browser events and which layout can render on the server.
2. **State ownership and typed contracts:** Follow a command from `components/commands.tsx` through `hooks/use-session.ts` and `lib/api.ts`. Compare the frontend schema with `backend/schemas.py`. Notice how one snapshot drives every view.
3. **Graph rendering:** Read `components/dependency-graph.tsx`. Change a score, then close a parent, and compare how the viewport behaves. Separate node coordinates from tab state.
4. **Interaction and accessibility:** Follow selection into the details sheet, try keyboard-only operation, and turn on reduced motion. Read the Playwright journeys to see how those behaviors can be verified without mocking Python.
