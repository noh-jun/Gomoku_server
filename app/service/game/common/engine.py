"""Structural contract implemented by every room-owned game service."""

from __future__ import annotations

from typing import Optional, Protocol

from ....board import Color
from ....config import GameSettings
from ....game_type import GameType
from .result import GameOverReason, GameStatus, MoveResult, ResignResult, TimeoutResult


class GameEngine(Protocol):
    @property
    def game_type(self) -> GameType: ...

    @property
    def settings(self) -> GameSettings: ...

    @property
    def board_size(self) -> int: ...

    @property
    def current_turn(self) -> Optional[Color]: ...

    @property
    def status(self) -> GameStatus: ...

    @property
    def winner(self) -> Optional[Color]: ...

    @property
    def loser(self) -> Optional[Color]: ...

    @property
    def reason(self) -> Optional[GameOverReason]: ...

    @property
    def last_move(self) -> Optional[tuple[int, int]]: ...

    def start(self) -> None: ...

    def suspend(self) -> None: ...

    def reset(
        self,
        starting_color: Optional[Color] = None,
        status: GameStatus = GameStatus.PLAYING,
    ) -> None: ...

    def make_move(self, color: Color, x: object, y: object) -> MoveResult: ...

    def handle_timeout(self) -> TimeoutResult: ...

    def resign(self, color: Color) -> ResignResult: ...

    def board_snapshot(self) -> list[list[Optional[str]]]: ...
