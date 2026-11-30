"""Game-service result values independent from the active legacy engines."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from ....board import Color
from ....game_type import GameType


class GameStatus(str, Enum):
    WAITING = "WAITING"
    PLAYING = "PLAYING"
    FINISHED = "FINISHED"


class GameOverReason(str, Enum):
    LINE_COMPLETED = "line_completed"
    DRAW = "draw"
    NO_PLAYABLE_MOVE = "no_playable_move"
    BOARD_FULL = "board_full"
    RESIGNATION = "resignation"


@dataclass(frozen=True)
class CellChange:
    """One authoritative transition of a board cell."""

    x: int
    y: int
    before: Optional[Color]
    after: Optional[Color]


@dataclass(frozen=True)
class MoveResult:
    x: int
    y: int
    color: Color
    next_turn: Optional[Color]
    status: GameStatus
    winner: Optional[Color] = None
    loser: Optional[Color] = None
    reason: Optional[GameOverReason] = None
    changes: tuple[CellChange, ...] = ()

    @property
    def is_game_over(self) -> bool:
        return self.status is GameStatus.FINISHED


@dataclass(frozen=True)
class ResignResult:
    game_type: GameType
    winner: Color
    loser: Color
    reason: GameOverReason = GameOverReason.RESIGNATION


@dataclass(frozen=True)
class TimeoutResult:
    timed_out_color: Color
    current_turn: Optional[Color]
    automatic_move: Optional[MoveResult] = None
