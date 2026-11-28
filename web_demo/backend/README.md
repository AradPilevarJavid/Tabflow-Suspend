# TabFlow demo API

Run these commands from the repository root with Python 3.11 or later:

```sh
python -m venv web_demo/backend/.venv
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements.txt
web_demo/backend/.venv/bin/python -m uvicorn web_demo.backend.app:app --host 127.0.0.1 --port 8000
```

OpenAPI documentation is available at `/docs`. The API uses the same
`tabflow.session.Session` as the command line. The browser demo uses the
binary heap, and its heap entries are in exact array order.

| Request | Response |
| --- | --- |
| `POST /api/sessions` | `201`, with `session_id` and initial `state` |
| `GET /api/sessions/{session_id}/state` | `200`, with the current state |
| `POST /api/sessions/{session_id}/commands` | Accepts `{"command":"LIST"}`; returns `200`, with the command's `output` lines and updated `state` |

Tab IDs are decimal strings so JavaScript can display IDs above its safe
integer limit without rounding. A root tab has `parent_id: null`.
`score_display` uses the same rounding and formatting as the CLI.

Command errors from the simulator return `200` with an `Error:` output line
and unchanged state. Invalid request bodies return `422`. A command after
`END` returns `409`; the ended state remains readable. An unknown or expired
session returns `404`. Error responses have a `detail` message.

Sessions are local to the server process. Use one Uvicorn worker; restarting
it clears all sessions. Sessions expire after 30 minutes without use.
The server accepts up to 100 sessions at a time (`503` at capacity) and 1,000
commands per session (`429` at the limit). Create a new session to continue
after reaching the command limit. Responses are marked `Cache-Control: no-store`.

To run the backend tests:

```sh
web_demo/backend/.venv/bin/python -m pip install -r web_demo/backend/requirements-test.txt
web_demo/backend/.venv/bin/python -m unittest -v web_demo.backend.test_api
```
