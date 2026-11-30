"""Timeout policies select actions without mutating a game service."""

from __future__ import annotations

from dataclasses import dataclass
import secrets
from typing import Callable, Protocol, Sequence, TypeAlias

from .....board import Color
from .action import PlaceMoveAction, SkipTurnAction, TimeoutAction

Coordinate: TypeAlias = tuple[int, int]
MoveSelector: TypeAlias = Callable[[Sequence[Coordinate]], Coordinate]


class TimeoutPolicyError(ValueError):
    pass


@dataclass(frozen=True)
class TimeoutState:
    timed_out_color: Color
    legal_moves: tuple[Coordinate, ...] = ()


class TimeoutPolicy(Protocol):
    def select_action(self, state: TimeoutState) -> TimeoutAction: ...


class SkipTurnTimeoutPolicy:
    def select_action(self, state: TimeoutState) -> TimeoutAction:
        return SkipTurnAction()


class RandomLegalMoveTimeoutPolicy:
    def __init__(self, selector: MoveSelector = secrets.choice) -> None:
        self._selector = selector

    def select_action(self, state: TimeoutState) -> TimeoutAction:
        if not state.legal_moves:
            raise TimeoutPolicyError("A random timeout move requires a legal move.")
        selected = self._selector(state.legal_moves)
        if selected not in state.legal_moves:
            raise TimeoutPolicyError("The selector returned an illegal timeout move.")
        return PlaceMoveAction(*selected)
