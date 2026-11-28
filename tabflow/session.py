"""Parse commands and maintain session state and the suspension frontier."""

from __future__ import annotations

import math
import re

from .expression import EvaluationError, Expression, FormulaError
from .heaps import BinaryHeap, FibonacciHeap
from .tabs import Tab, TabEntry, TabRegistry


class CommandError(ValueError):
    """Invalid command or operation on the current session."""


_INTEGER = re.compile(r"[+-]?[0-9]+")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")


def _integer(text: str, name: str, minimum: int = 1) -> int:
    message = f"{name} must be a {'positive' if minimum else 'nonnegative'} integer"
    if not _INTEGER.fullmatch(text):
        raise CommandError(message)
    try:
        value = int(text)
    except ValueError:
        raise CommandError(f"{name} has too many digits") from None
    if value < minimum:
        raise CommandError(message)
    return value


def _number(text: str, name: str, *, nonnegative: bool = True) -> float:
    constraint = "nonnegative finite" if nonnegative else "finite"
    if not _NUMBER.fullmatch(text):
        raise CommandError(f"{name} must be a {constraint} number")
    value = float(text)
    # Check the spelling as well, so a tiny negative cannot underflow to zero
    # and pass validation. Literal negative zero is still zero.
    negative = nonnegative and text.startswith("-") and any(c in "123456789" for c in text)
    if not math.isfinite(value) or negative:
        raise CommandError(f"{name} must be a {constraint} number")
    return value


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise CommandError(f"{name} is not finite")
    return value


def format_score(score: float) -> str:
    rounded = f"{score:.2f}"
    if rounded == "-0.00":
        return "0"
    if rounded.endswith(".00"):
        return rounded[:-3]
    return rounded


class Session:
    """The heap contains exactly the active tabs with no active children."""

    def __init__(self, backend: str = "binary") -> None:
        self._heap: BinaryHeap | FibonacciHeap
        if backend == "binary":
            self._heap = BinaryHeap()
        elif backend == "fibonacci":
            self._heap = FibonacciHeap()
        else:
            raise ValueError(f"unknown heap backend: {backend}")
        self._registry = TabRegistry()
        self._active: list[Tab] = []
        self._suspended: list[Tab] = []
        self._formula: Expression | None = None
        self._formula_source: str | None = None
        self._traversals: tuple[str, str, str] | None = None
        self.ended = False

    def snapshot(self) -> dict[str, object]:
        """Copy the simulator state for the binary heap visualizer."""
        if not isinstance(self._heap, BinaryHeap):
            raise ValueError("visualizer snapshots require the binary heap")

        def tab_state(tab: Tab) -> dict[str, object]:
            return {
                "id": str(tab.id),
                "parent_id": str(tab.parent.id) if tab.parent is not None else None,
                "visits": tab.visits,
                "idle": tab.idle,
                "base_score": tab.base_score,
                "bonus": tab.bonus,
                "score": tab.score,
                "score_display": format_score(tab.score),
                "active_children": tab.active_children,
                "eligible": tab.active and tab.active_children == 0,
            }

        traversals = None
        if self._traversals is not None:
            preorder, inorder, postorder = self._traversals
            traversals = {"preorder": preorder, "inorder": inorder, "postorder": postorder}
        return {
            "formula_set": self._formula is not None,
            "formula": self._formula_source,
            "traversals": traversals,
            "ended": self.ended,
            "heap_backend": "binary",
            "active_tabs": [tab_state(tab) for tab in sorted(self._active, key=lambda t: t.id)],
            "suspended_tabs": [tab_state(tab) for tab in sorted(self._suspended, key=lambda t: t.id)],
            "heap": {
                "kind": "binary",
                "entries": [
                    {"tab_id": str(tab_id), "score": score, "score_display": format_score(score)}
                    for tab_id, score in self._heap.snapshot_array()
                ],
            },
        }

    def execute(self, line: str) -> list[str]:
        """Process one line, returning exactly the lines to print."""
        parts = line.split(maxsplit=1)
        if not parts or self.ended:
            return []
        command = parts[0]
        payload = parts[1].rstrip() if len(parts) == 2 else ""
        try:
            if command == "FORMULA":
                return self._set_formula(payload)
            args = payload.split()
            match command:
                case "OPEN" if len(args) == 4:
                    return [self._open(*args)]
                case "CLOSE" if len(args) == 1:
                    return [self._close(_integer(args[0], "id"))]
                case "BOOST" if len(args) == 2:
                    return [self._boost(_integer(args[0], "id"), args[1])]
                case "IDLE" if len(args) == 1:
                    return [self._idle(args[0])]
                case "SUSPEND" if len(args) == 1:
                    return self._suspend(_integer(args[0], "k"))
                case "LIST" if not args:
                    return self._list_tabs()
                case "END" if not args:
                    self.ended = True
                    return ["Session ended."]
                case "OPEN" | "CLOSE" | "BOOST" | "IDLE" | "SUSPEND" | "LIST" | "END":
                    raise CommandError(f"wrong number of arguments for {command}")
                case _:
                    raise CommandError(f"unknown command {command}")
        except (CommandError, FormulaError, EvaluationError) as error:
            return [f"Error: {error}"]

    def _set_formula(self, payload: str) -> list[str]:
        if self._formula is not None:
            raise CommandError("FORMULA can only be set once, before the first OPEN")
        formula = Expression.parse(payload)
        preorder, inorder, postorder = formula.traversals()
        self._formula = formula
        self._formula_source = payload
        self._traversals = (preorder, inorder, postorder)
        return [
            "Formula accepted.",
            f"  preorder : {preorder}",
            f"  inorder : {inorder}",
            f"  postorder: {postorder}",
        ]

    @staticmethod
    def _field(argument: str, name: str) -> str:
        key, equals, value = argument.partition("=")
        if key != name or not equals:
            raise CommandError(f"expected {name}=<value>")
        return value

    @staticmethod
    def _add_to_state(tabs: list[Tab], tab: Tab) -> None:
        tab.state_index = len(tabs)
        tabs.append(tab)

    @staticmethod
    def _remove_from_state(tabs: list[Tab], tab: Tab) -> None:
        index = tab.state_index
        last = tabs.pop()
        if last is not tab:
            tabs[index] = last
            last.state_index = index
        tab.state_index = -1

    def _open(self, id_text: str, parent_arg: str, visits_arg: str, idle_arg: str) -> str:
        if self._formula is None:
            raise CommandError("set FORMULA before opening a tab")
        tab_id = _integer(id_text, "id")
        parent_id = _integer(self._field(parent_arg, "parent"), "parent", minimum=0)
        visits = _number(self._field(visits_arg, "visits"), "visits")
        idle = _number(self._field(idle_arg, "idle"), "idle")
        if self._registry.find(tab_id) is not None:
            raise CommandError(f"tab id {tab_id} has already been used")
        parent = None
        if parent_id:
            entry = self._registry.find(parent_id)
            if entry is None or entry.tab is None or not entry.tab.active:
                raise CommandError(f"parent T{parent_id} must be an active tab")
            parent = entry.tab
        score = self._formula.evaluate(visits, idle)
        tab = Tab(tab_id, visits, idle, score, score)
        if parent is not None:
            if parent.active_children == 0:
                self._heap.remove(parent)
            tab.attach_to(parent)
        self._registry.add(tab)
        self._add_to_state(self._active, tab)
        self._heap.push(tab)
        return f"Opened T{tab_id} (score {format_score(score)})"

    def _existing(self, tab_id: int) -> tuple[TabEntry, Tab]:
        entry = self._registry.find(tab_id)
        if entry is None or entry.tab is None:
            raise CommandError(f"tab T{tab_id} does not exist")
        return entry, entry.tab

    def _close(self, tab_id: int) -> str:
        entry, tab = self._existing(tab_id)
        if tab.active and tab.active_children == 0:
            self._heap.remove(tab)
        self._remove_from_state(self._active if tab.active else self._suspended, tab)
        parent = tab.parent
        tab.detach()
        if tab.active and parent is not None and parent.active_children == 0:
            self._heap.push(parent)
        while tab.first_child is not None:
            tab.first_child.detach()
        entry.tab = None
        return f"Closed T{tab_id}"

    def _boost(self, tab_id: int, points_text: str) -> str:
        _, tab = self._existing(tab_id)
        if not tab.active:
            raise CommandError(f"tab T{tab_id} is suspended")
        points = _number(points_text, "points", nonnegative=False)
        old = tab.score
        bonus = _finite(tab.bonus + points, "bonus")
        score = _finite(tab.base_score + bonus, "score")
        if tab.active_children == 0:
            self._heap.update_score(tab, score)
        else:
            tab.score = score
        tab.bonus = bonus
        return f"Boosted T{tab_id}: score {format_score(old)} -> {format_score(score)}"

    def _idle(self, minutes_text: str) -> str:
        minutes = _number(minutes_text, "minutes")
        output = f"Idle time advanced by {minutes_text} minutes"
        if not self._active:
            return output
        formula = self._formula
        assert formula is not None  # A tab can only open after FORMULA.
        # Stage every calculation before modifying any tab or heap key.
        pending: list[tuple[Tab, float, float, float]] = []
        for tab in self._active:
            try:
                idle = _finite(tab.idle + minutes, "idle")
                base = formula.evaluate(tab.visits, idle)
                score = _finite(base + tab.bonus, "score")
            except (CommandError, EvaluationError) as error:
                raise CommandError(f"IDLE failed for T{tab.id}: {error}") from None
            pending.append((tab, idle, base, score))

        heap_updates: list[tuple[Tab, float]] = []
        for tab, idle, base, score in pending:
            tab.idle, tab.base_score = idle, base
            if tab.active_children == 0:
                heap_updates.append((tab, score))
            else:
                tab.score = score
        self._heap.rebuild(heap_updates)
        return output

    def _suspend(self, count: int) -> list[str]:
        output: list[str] = []
        for index in range(1, count + 1):
            if not self._heap:
                output.append("No more active tabs")
                break
            tab = self._heap.pop_min()
            self._remove_from_state(self._active, tab)
            tab.active = False
            self._add_to_state(self._suspended, tab)
            if tab.parent is not None:
                tab.parent.active_children -= 1
                if tab.parent.active_children == 0:
                    self._heap.push(tab.parent)
            output.append(f"Suspend {index}: T{tab.id} (score {format_score(tab.score)})")
        return output

    def _list_tabs(self) -> list[str]:
        active = " | ".join(
            f"T{tab.id} score={format_score(tab.score)} parent={tab.parent.id if tab.parent else 0}"
            for tab in sorted(self._active, key=lambda tab: tab.id)
        )
        suspended = ", ".join(f"T{tab.id}" for tab in sorted(self._suspended, key=lambda tab: tab.id))
        return [f"Active:    {active or 'none'}", f"Suspended: {suspended or 'none'}"]
