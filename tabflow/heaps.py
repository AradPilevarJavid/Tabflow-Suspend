"""Two min priority queues ordered by (score, tab ID)."""

from __future__ import annotations

from collections.abc import Iterable

from .tabs import Tab

def _key(tab: Tab) -> tuple[float, int]:
    return tab.score, tab.id


class BinaryHeap:
    """An array heap that stores each tab's current index on the tab."""

    def __init__(self) -> None:
        self._tabs: list[Tab] = []

    def __bool__(self) -> bool:
        return bool(self._tabs)

    def snapshot_array(self) -> tuple[tuple[int, float], ...]:
        """Copy scalar heap keys in actual array order."""
        return tuple((tab.id, tab.score) for tab in self._tabs)

    def push(self, tab: Tab) -> None:
        tab.heap_index = len(self._tabs)
        self._tabs.append(tab)
        self._sift_up(tab.heap_index)

    def pop_min(self) -> Tab:
        if not self._tabs:
            raise IndexError("pop from an empty heap")
        tab = self._tabs[0]
        self.remove(tab)
        return tab

    def remove(self, tab: Tab) -> None:
        index = self._index_of(tab)
        last = self._tabs.pop()
        tab.heap_index = -1
        if index < len(self._tabs):
            self._tabs[index] = last
            last.heap_index = index
            self._repair_at(index)

    def update_score(self, tab: Tab, new_score: float) -> None:
        index = self._index_of(tab)
        tab.score = new_score
        self._repair_at(index)

    def rebuild(self, updates: Iterable[tuple[Tab, float]]) -> None:
        """Apply a batch of scores, then heapify bottom up in O(n)."""
        for tab, new_score in updates:
            tab.score = new_score
        for index in range(len(self._tabs) // 2 - 1, -1, -1):
            self._sift_down(index)

    def _index_of(self, tab: Tab) -> int:
        index = tab.heap_index
        if index < 0 or index >= len(self._tabs) or self._tabs[index] is not tab:
            raise KeyError(tab.id)
        return index

    def _swap(self, first: int, second: int) -> None:
        tabs = self._tabs
        tabs[first], tabs[second] = tabs[second], tabs[first]
        tabs[first].heap_index = first
        tabs[second].heap_index = second

    def _repair_at(self, index: int) -> None:
        if index > 0 and _key(self._tabs[index]) < _key(self._tabs[(index - 1) // 2]):
            self._sift_up(index)
        else:
            self._sift_down(index)

    def _sift_up(self, index: int) -> None:
        while index > 0:
            parent = (index - 1) // 2
            if _key(self._tabs[parent]) <= _key(self._tabs[index]):
                break
            self._swap(parent, index)
            index = parent

    def _sift_down(self, index: int) -> None:
        size = len(self._tabs)
        while (left := 2 * index + 1) < size:
            right = left + 1
            child = left
            if right < size and _key(self._tabs[right]) < _key(self._tabs[left]):
                child = right
            if _key(self._tabs[index]) <= _key(self._tabs[child]):
                break
            self._swap(index, child)
            index = child


class _FibNode:
    """Root and child lists share the same circular doubly linked structure."""

    __slots__ = ("tab", "parent", "child", "left", "right", "degree", "marked")

    def __init__(self, tab: Tab) -> None:
        self.tab = tab
        self.parent: _FibNode | None = None
        self.child: _FibNode | None = None
        self.left = self
        self.right = self
        self.degree = 0
        self.marked = False


class FibonacciHeap:
    """A Fibonacci heap with direct handles and cascading cuts.

    Insertion and decreases take O(1) amortized time. Extracting the
    minimum, arbitrary removal, and score increases take O(log n)
    amortized time.
    """

    def __init__(self) -> None:
        self._min: _FibNode | None = None

    def __bool__(self) -> bool:
        return self._min is not None

    def push(self, tab: Tab) -> None:
        node = _FibNode(tab)
        tab.heap_node = node
        self._add_root(node)

    def pop_min(self) -> Tab:
        if self._min is None:
            raise IndexError("pop from an empty heap")
        node = self._min
        self._remove_root(node)
        return node.tab

    def remove(self, tab: Tab) -> None:
        node = self._node_of(tab)
        if node.parent is not None:
            parent = node.parent
            self._cut(node, parent)
            self._cascade(parent)
        self._remove_root(node)

    def update_score(self, tab: Tab, new_score: float) -> None:
        node = self._node_of(tab)
        if new_score > tab.score:
            self.remove(tab)
            tab.score = new_score
            self.push(tab)
            return

        tab.score = new_score
        parent = node.parent
        if parent is not None and _key(tab) < _key(parent.tab):
            self._cut(node, parent)
            self._cascade(parent)
        if self._min is not None and _key(tab) < _key(self._min.tab):
            self._min = node

    def rebuild(self, updates: Iterable[tuple[Tab, float]]) -> None:
        """Use decrease-key for decreases and delete/reinsert for increases."""
        for tab, new_score in updates:
            self.update_score(tab, new_score)

    @staticmethod
    def _node_of(tab: Tab) -> _FibNode:
        if tab.heap_node is None:
            raise KeyError(tab.id)
        return tab.heap_node

    @staticmethod
    def _insert_after(anchor: _FibNode, node: _FibNode) -> None:
        node.left = anchor
        node.right = anchor.right
        anchor.right.left = node
        anchor.right = node

    @staticmethod
    def _detach(node: _FibNode) -> _FibNode | None:
        """Isolate node and return a neighbor, or None if its ring is empty."""
        next_node = None if node.right is node else node.right
        node.left.right = node.right
        node.right.left = node.left
        node.left = node
        node.right = node
        return next_node

    def _add_root(self, node: _FibNode) -> None:
        node.parent = None
        node.marked = False
        if self._min is None:
            self._min = node
        else:
            self._insert_after(self._min, node)
            if _key(node.tab) < _key(self._min.tab):
                self._min = node

    def _cut(self, node: _FibNode, parent: _FibNode) -> None:
        neighbor = self._detach(node)
        if parent.child is node:
            parent.child = neighbor
        parent.degree -= 1
        self._add_root(node)

    def _cascade(self, node: _FibNode) -> None:
        # A nonroot can lose one child before it must also move to the root list.
        while node.parent is not None:
            if not node.marked:
                node.marked = True
                return
            parent = node.parent
            self._cut(node, parent)
            node = parent

    def _remove_root(self, node: _FibNode) -> None:
        was_min = node is self._min
        neighbor = self._detach(node)
        if was_min:
            self._min = neighbor

        child = node.child
        while child is not None:
            next_child = self._detach(child)
            self._add_root(child)
            child = next_child
        node.child = None
        node.degree = 0
        node.tab.heap_node = None

        if was_min:
            self._consolidate()

    def _link_child(self, parent: _FibNode, child: _FibNode) -> None:
        child.parent = parent
        child.marked = False
        if parent.child is None:
            parent.child = child
        else:
            self._insert_after(parent.child, child)
        parent.degree += 1

    def _consolidate(self) -> None:
        # Consume the root ring and link roots of equal degree until distinct.
        roots_by_degree: list[_FibNode | None] = []
        pending = self._min
        self._min = None
        while pending is not None:
            root = pending
            pending = self._detach(root)
            while True:
                degree = root.degree
                while degree >= len(roots_by_degree):
                    roots_by_degree.append(None)
                other = roots_by_degree[degree]
                if other is None:
                    roots_by_degree[degree] = root
                    break
                roots_by_degree[degree] = None
                if _key(other.tab) < _key(root.tab):
                    root, other = other, root
                self._link_child(root, other)

        for root in roots_by_degree:
            if root is not None:
                self._add_root(root)
