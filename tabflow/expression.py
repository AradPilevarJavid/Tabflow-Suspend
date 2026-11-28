"""Parse and evaluate the scoring language using an explicit expression tree."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
import math
import re


class FormulaError(ValueError):
    """A syntax error at a one-based position within the formula."""

    def __init__(self, reason: str, position: int) -> None:
        self.position = position
        super().__init__(f"{reason} at position {position}")


class EvaluationError(ValueError):
    """A formula cannot be evaluated to a finite real number."""


@dataclass(frozen=True, slots=True)
class _Node:
    text: str
    value: float | None = None
    left: _Node | None = None
    right: _Node | None = None


_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]*)?|\.[0-9]+")
_NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*")
_VARIABLES = ("visits", "idle")
_BINARY_OPERATORS = ("+", "-", "*", "/", "^")


def _precedence(operator: str) -> int:
    if operator == "^":
        return 4
    if operator == "neg":
        return 3
    if operator in ("*", "/"):
        return 2
    return 1


def _tokens(text: str) -> Iterator[tuple[str, int, float | None]]:
    """Yield the original spelling, character position, and optional number."""
    i = 0
    while i < len(text):
        character = text[i]
        position = i + 1
        if character.isspace():
            i += 1
            continue
        if character in "+-*/^()":
            yield character, position, None
            i += 1
            continue
        number = _NUMBER.match(text, i)
        if number is not None:
            spelling = number.group()
            value = float(spelling)
            if not math.isfinite(value):
                raise FormulaError("numeric literal is out of range", position)
            yield spelling, position, value
            i = number.end()
            continue
        name = _NAME.match(text, i)
        if name is not None:
            spelling = name.group()
            if spelling not in _VARIABLES:
                raise FormulaError(f"unknown variable {spelling!r}", position)
            yield spelling, position, None
            i = name.end()
            continue
        raise FormulaError(f"unexpected character {character!r}", position)


def _parse_tree(text: str) -> _Node:
    """Reduce operators onto a stack of subtrees as their operands become known."""
    operators: list[tuple[str, int]] = []
    operands: list[_Node] = []
    expect_operand = True

    def reduce_operator() -> None:
        operator, _ = operators.pop()
        if operator == "neg":
            operands.append(_Node(operator, left=operands.pop()))
        else:
            right = operands.pop()
            operands.append(_Node(operator, left=operands.pop(), right=right))

    for token, position, value in _tokens(text):
        if expect_operand:
            if value is not None or token in _VARIABLES:
                operands.append(_Node(token, value))
                expect_operand = False
            elif token == "(":
                operators.append((token, position))
            elif token == "-":
                # A prefix operator starts an operand, so it never reduces an
                # operator to its left. In particular, this permits 2 ^ -3.
                operators.append(("neg", position))
            else:
                raise FormulaError(f"expected an operand, found {token!r}", position)
        elif token == ")":
            while operators and operators[-1][0] != "(":
                reduce_operator()
            if not operators:
                raise FormulaError("unmatched closing parenthesis", position)
            operators.pop()
        elif token in _BINARY_OPERATORS:
            precedence = _precedence(token)
            while operators and operators[-1][0] != "(":
                pending = operators[-1][0]
                if _precedence(pending) < precedence or (
                    pending == token == "^"
                ):
                    break
                reduce_operator()
            operators.append((token, position))
            expect_operand = True
        else:
            raise FormulaError(f"expected an operator, found {token!r}", position)

    if expect_operand:
        raise FormulaError("expected an operand", len(text) + 1)
    while operators:
        operator, position = operators[-1]
        if operator == "(":
            raise FormulaError("unclosed parenthesis", position)
        reduce_operator()
    return operands[0]


def _binary(operator: str, left: float, right: float) -> float:
    if operator == "+":
        return left + right
    if operator == "-":
        return left - right
    if operator == "*":
        return left * right
    if operator == "/":
        if right == 0:
            raise EvaluationError("division by zero")
        return left / right
    if left == 0 and right < 0:
        raise EvaluationError("zero cannot be raised to a negative power")
    try:
        return math.pow(left, right)
    except ValueError as error:
        raise EvaluationError("exponentiation has no real result") from error
    except OverflowError as error:
        raise EvaluationError("exponentiation result is out of range") from error


class Expression:
    """An immutable scoring tree with an evaluation order derived from it."""

    def __init__(self, root: _Node) -> None:
        self._root = root
        # Visit right before left, then reverse root/right/left into postorder.
        stack = [root]
        nodes: list[_Node] = []
        while stack:
            node = stack.pop()
            nodes.append(node)
            if node.left is not None:
                stack.append(node.left)
            if node.right is not None:
                stack.append(node.right)
        self._postorder = tuple(reversed(nodes))

    @classmethod
    def parse(cls, text: str) -> Expression:
        return cls(_parse_tree(text))

    def evaluate(self, visits: float, idle: float) -> float:
        if not math.isfinite(visits) or not math.isfinite(idle):
            raise EvaluationError("visits and idle must be finite")

        values: list[float] = []
        for node in self._postorder:
            if node.value is not None:
                value = node.value
            elif node.text == "visits":
                value = visits
            elif node.text == "idle":
                value = idle
            elif node.text == "neg":
                value = -values.pop()
            else:
                right = values.pop()
                value = _binary(node.text, values.pop(), right)
            if not math.isfinite(value):
                raise EvaluationError(f"result of {node.text!r} is out of range")
            values.append(value)
        return values[0]

    def traversals(self) -> tuple[str, str, str]:
        preorder: list[str] = []
        inorder: list[str] = []
        tasks: list[_Node | str] = [self._root]
        while tasks:
            item = tasks.pop()
            if isinstance(item, str):
                inorder.append(item)
                continue
            preorder.append(item.text)
            if item.left is None:
                inorder.append(item.text)
            elif item.right is None:
                inorder.append("(-")
                tasks.extend((")", item.left))
            else:
                inorder.append("(")
                tasks.extend((")", item.right, f" {item.text} ", item.left))
        return (
            " ".join(preorder),
            "".join(inorder),
            " ".join(node.text for node in self._postorder),
        )
