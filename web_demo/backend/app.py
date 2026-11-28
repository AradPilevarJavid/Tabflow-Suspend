"""Run from the repository root: uvicorn web_demo.backend.app:app."""

from collections.abc import Callable
from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .schemas import CommandBody, CommandResponse, CreationResponse, ErrorResponse, State
from .sessions import CommandLimit, SessionCapacity, SessionMissing, SessionStore


class NoStoreMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def with_no_store(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)
        await self.app(scope, receive, with_no_store if scope["type"] == "http" else send)


def create_app(
    *,
    ttl_seconds: float = 30 * 60,
    max_sessions: int = 100,
    max_commands: int = 1000,
    clock: Callable[[], float] = time.monotonic,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.sessions = SessionStore(ttl_seconds, max_sessions, clock, max_commands=max_commands)
        try:
            yield
        finally:
            del application.state.sessions

    application = FastAPI(title="TabFlow Demo API", lifespan=lifespan)
    application.add_middleware(NoStoreMiddleware)

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            {"detail": "Send one non-empty command line of at most 4096 characters."},
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    @application.exception_handler(Exception)
    async def unexpected_error(_request: Request, _error: Exception) -> JSONResponse:
        return JSONResponse(
            {"detail": "An internal server error occurred."},
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            headers={"Cache-Control": "no-store"},
        )

    @application.post(
        "/api/sessions", status_code=status.HTTP_201_CREATED, response_model=CreationResponse,
        responses={503: {"model": ErrorResponse}},
    )
    def create_session(request: Request) -> dict[str, object]:
        try:
            session_id, session = request.app.state.sessions.create()
        except SessionCapacity:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Session capacity reached") from None
        return {"session_id": session_id, "state": session.snapshot()}

    @application.get(
        "/api/sessions/{session_id}/state", response_model=State,
        responses={404: {"model": ErrorResponse}},
    )
    def session_state(session_id: str, request: Request) -> dict[str, object]:
        try:
            with request.app.state.sessions.lease(session_id) as session:
                return session.snapshot()
        except SessionMissing:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found or expired") from None

    @application.post(
        "/api/sessions/{session_id}/commands", response_model=CommandResponse,
        responses={code: {"model": ErrorResponse} for code in (404, 409, 422, 429)},
    )
    def run_command(session_id: str, body: CommandBody, request: Request) -> dict[str, object]:
        try:
            with request.app.state.sessions.lease(session_id, for_command=True) as session:
                if session.ended:
                    raise HTTPException(status.HTTP_409_CONFLICT, "Session has ended")
                return {"output": session.execute(body.command), "state": session.snapshot()}
        except SessionMissing:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Session not found or expired") from None
        except CommandLimit:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Session command limit reached") from None

    return application


app = create_app()
