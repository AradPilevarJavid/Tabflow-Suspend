"""Session records, direct child links, and a table of used identifiers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .heaps import _FibNode


@dataclass(slots=True, eq=False)
class Tab:
    id: int
    visits: float
    idle: float
    base_score: float
    score: float
    bonus: float = 0.0
    active: bool = True
    state_index: int = -1
    heap_index: int = -1
    heap_node: _FibNode | None = None
    parent: Tab | None = None
    first_child: Tab | None = None
    previous_sibling: Tab | None = None
    next_sibling: Tab | None = None
    active_children: int = 0

    def attach_to(self, parent: Tab) -> None:
        self.parent = parent
        self.next_sibling = parent.first_child
        if self.next_sibling is not None:
            self.next_sibling.previous_sibling = self
        parent.first_child = self
        if self.active:
            parent.active_children += 1

    def detach(self) -> None:
        parent = self.parent
        if parent is None:
            return
        if self.previous_sibling is None:
            parent.first_child = self.next_sibling
        else:
            self.previous_sibling.next_sibling = self.next_sibling
        if self.next_sibling is not None:
            self.next_sibling.previous_sibling = self.previous_sibling
        if self.active:
            parent.active_children -= 1
        self.parent = self.previous_sibling = self.next_sibling = None


@dataclass(slots=True)
class TabEntry:
    id: int
    tab: Tab | None  # None means the identifier was used and then closed.
    next: TabEntry | None


class TabRegistry:
    """Separate chaining; grow geometrically to keep a low load factor."""

    def __init__(self) -> None:
        self._buckets: list[TabEntry | None] = [None] * 16
        self._size = 0

    def find(self, tab_id: int) -> TabEntry | None:
        entry = self._buckets[hash(tab_id) % len(self._buckets)]
        while entry is not None and entry.id != tab_id:
            entry = entry.next
        return entry

    def add(self, tab: Tab) -> None:
        if (self._size + 1) * 4 > len(self._buckets) * 3:
            self._grow()
        index = hash(tab.id) % len(self._buckets)
        self._buckets[index] = TabEntry(tab.id, tab, self._buckets[index])
        self._size += 1

    def _grow(self) -> None:
        buckets: list[TabEntry | None] = [None] * (len(self._buckets) * 2)
        for entry in self._buckets:
            while entry is not None:
                following = entry.next
                index = hash(entry.id) % len(buckets)
                entry.next = buckets[index]
                buckets[index] = entry
                entry = following
        self._buckets = buckets
