"""Immutable actions selected by timeout policies."""

from dataclasses import dataclass
from typing import TypeAlias


@dataclass(frozen=True)
class SkipTurnAction:
    pass


@dataclass(frozen=True)
class PlaceMoveAction:
    x: int
    y: int


TimeoutAction: TypeAlias = SkipTurnAction | PlaceMoveAction
