"""Run with python -m unittest web_demo.backend.test_api."""

from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Event
from unittest import IsolatedAsyncioTestCase, TestCase

from httpx import ASGITransport, AsyncClient

from tabflow.session import Session

from .app import create_app
from .sessions import SessionCapacity, SessionMissing, SessionStore


class ApiTests(IsolatedAsyncioTestCase):
    command_limit = 10

    async def asyncSetUp(self) -> None:
        self.now = 0.0
        application = create_app(
            ttl_seconds=10, max_sessions=2, max_commands=self.command_limit, clock=lambda: self.now
        )
        self.lifespan = application.router.lifespan_context(application)
        await self.lifespan.__aenter__()
        self.addAsyncCleanup(self.lifespan.__aexit__, None, None, None)
        self.client = AsyncClient(transport=ASGITransport(app=application), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

    async def create_session(self) -> tuple[str, dict]:
        response = await self.client.post("/api/sessions")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        data = response.json()
        return data["session_id"], data["state"]

    async def command(self, session_id: str, command: str):
        return await self.client.post(
            f"/api/sessions/{session_id}/commands", json={"command": command}
        )

    async def test_matches_cli_and_reports_frontier(self) -> None:
        session_id, initial = await self.create_session()
        self.assertEqual(initial["heap"], {"kind": "binary", "entries": []})
        self.assertEqual(initial["heap_backend"], "binary")
        self.assertFalse(initial["formula_set"])
        self.assertIsNone(initial["formula"])
        self.assertIsNone(initial["traversals"])
        self.assertFalse(initial["ended"])
        direct = Session()
        for command in (
            "FORMULA visits * 3 - idle",
            "OPEN 9007199254740993 parent=0 visits=1 idle=20",
            "OPEN 99 parent=9007199254740993 visits=3 idle=4",
            "OPEN 54 parent=0 visits=2 idle=30",
            "BOOST 54 30",
        ):
            response = await self.command(session_id, command)
            self.assertEqual(response.status_code, 200)
            last = response.json()
            self.assertEqual(last["output"], direct.execute(command))
        state = last["state"]
        self.assertEqual(state["formula"], "visits * 3 - idle")
        self.assertEqual(state["traversals"]["preorder"], "- * visits 3 idle")
        self.assertEqual([tab["id"] for tab in state["active_tabs"]], ["54", "99", "9007199254740993"])
        first, child, parent = state["active_tabs"]
        self.assertIsNone(first["parent_id"])
        self.assertEqual(child["parent_id"], parent["id"])
        self.assertTrue(child["eligible"])
        self.assertFalse(parent["eligible"])
        self.assertEqual(first["base_score"], -24)
        self.assertEqual(first["score_display"], "6")
        self.assertEqual([entry["tab_id"] for entry in state["heap"]["entries"]], ["99", "54"])
        suspended = (await self.command(session_id, "SUSPEND 1")).json()["state"]
        self.assertEqual(suspended["suspended_tabs"][0]["id"], "99")
        self.assertFalse(suspended["suspended_tabs"][0]["eligible"])
        self.assertEqual(suspended["heap"]["entries"][0]["tab_id"], "9007199254740993")

    async def test_domain_error_does_not_change_state(self) -> None:
        session_id, _ = await self.create_session()
        for command in (
            "FORMULA 1 / (idle - 10)",
            "OPEN 1 parent=0 visits=3 idle=0",
            "OPEN 2 parent=0 visits=0 idle=5",
        ):
            self.assertEqual((await self.command(session_id, command)).status_code, 200)
        before = (await self.client.get(f"/api/sessions/{session_id}/state")).json()
        response = await self.command(session_id, "IDLE 5")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["output"][0].startswith("Error:"))
        self.assertEqual(response.json()["state"], before)

    async def test_end_and_session_isolation(self) -> None:
        first, _ = await self.create_session()
        second, _ = await self.create_session()
        self.assertNotEqual(first, second)
        await self.command(first, "FORMULA 42")
        self.assertFalse((await self.client.get(f"/api/sessions/{second}/state")).json()["formula_set"])
        end = await self.command(first, "END")
        self.assertEqual(end.json()["output"], ["Session ended."])
        self.assertTrue(end.json()["state"]["ended"])
        rejected = await self.command(first, "LIST")
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(rejected.headers["Cache-Control"], "no-store")
        self.assertTrue((await self.client.get(f"/api/sessions/{first}/state")).json()["ended"])

    async def test_capacity_ttl_and_cache_headers(self) -> None:
        first, _ = await self.create_session()
        second, _ = await self.create_session()
        at_capacity = await self.client.post("/api/sessions")
        self.assertEqual(at_capacity.status_code, 503)
        self.assertEqual(at_capacity.headers["Cache-Control"], "no-store")
        self.now = 5
        self.assertEqual((await self.client.get(f"/api/sessions/{second}/state")).status_code, 200)
        self.now = 10
        for session_id in (first, "unknown"):
            response = await self.client.get(f"/api/sessions/{session_id}/state")
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual((await self.command(second, "LIST")).status_code, 200)
        await self.create_session()

    async def test_invalid_command_requests(self) -> None:
        session_id, startup = await self.create_session()
        for body in ({}, {"command": " "}, {"command": 123}, {"command": "LIST\nEND"},
                     {"command": "A" * 4097}, {"command": "END", "extra": True}):
            with self.subTest(body=str(body)[:35]):
                response = await self.client.post(f"/api/sessions/{session_id}/commands", json=body)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual((await self.client.get(f"/api/sessions/{session_id}/state")).json(), startup)

    async def test_command_limit_preserves_state(self) -> None:
        session_id, _ = await self.create_session()
        for _ in range(self.command_limit):
            response = await self.command(session_id, "LIST")
            self.assertEqual(response.status_code, 200)
        before_limit = response.json()["state"]
        limited = await self.command(session_id, "FORMULA visits")
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["Cache-Control"], "no-store")
        self.assertEqual(
            (await self.client.get(f"/api/sessions/{session_id}/state")).json(), before_limit
        )


class StoreTests(TestCase):
    def test_lease_pins_expiring_session_while_it_runs(self) -> None:
        now = 0.0
        store = SessionStore(10, 1, lambda: now)
        session_id, session = store.create()
        with store.lease(session_id) as leased:
            self.assertIs(leased, session)
            now = 20
            with self.assertRaises(SessionCapacity):
                store.create()
        now = 29
        with store.lease(session_id):
            pass
        now = 39
        with self.assertRaises(SessionMissing), store.lease(session_id):
            self.fail("lease returned an expired session")

    def test_mutations_to_the_same_session_are_serialized(self) -> None:
        store = SessionStore(10, 1, lambda: 0)
        session_id, _ = store.create()
        worker_started = Event()

        def worker() -> list[str]:
            worker_started.set()
            with store.lease(session_id) as leased:
                return leased.execute("LIST")

        with ThreadPoolExecutor(max_workers=1) as pool:
            with store.lease(session_id):
                future = pool.submit(worker)
                self.assertTrue(worker_started.wait(timeout=2))
                with self.assertRaises(TimeoutError):
                    future.result(timeout=0.05)
            self.assertEqual(future.result(timeout=2), ["Active:    none", "Suspended: none"])
