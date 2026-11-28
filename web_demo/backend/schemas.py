"""Request and response models for the browser-facing API."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CommandBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: Annotated[str, Field(strict=True, min_length=1, max_length=4096)]

    @field_validator("command")
    @classmethod
    def check_line(cls, command: str) -> str:
        if "\n" in command or "\r" in command or not command.strip():
            raise ValueError("command must be a single non-empty line")
        return command


class Traversals(BaseModel):
    preorder: str
    inorder: str
    postorder: str


class TabState(BaseModel):
    id: str
    parent_id: str | None
    visits: float
    idle: float
    base_score: float
    bonus: float
    score: float
    score_display: str
    active_children: int
    eligible: bool


class HeapEntry(BaseModel):
    tab_id: str
    score: float
    score_display: str


class HeapState(BaseModel):
    kind: Literal["binary"]
    entries: list[HeapEntry]


class State(BaseModel):
    formula_set: bool
    formula: str | None
    traversals: Traversals | None
    ended: bool
    heap_backend: Literal["binary"]
    active_tabs: list[TabState]
    suspended_tabs: list[TabState]
    heap: HeapState


class CreationResponse(BaseModel):
    session_id: str
    state: State


class CommandResponse(BaseModel):
    output: list[str]
    state: State


class ErrorResponse(BaseModel):
    detail: str
