"""Independent, stateful Gomoku game service."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, cast

from ....board import Board, Color, create_board, in_bounds, is_integer_coordinate
from ....config import (
    DEFAULT_BOARD_SIZE,
    DEFAULT_STARTING_COLOR,
    DEFAULT_WIN_LENGTH,
    GameSettings,
)
from ....errors import (
    ForbiddenMoveError,
    GameAlreadyFinishedError,
    GameNotStartedError,
    InvalidMoveError,
    NotYourTurnError,
    OutOfRangeError,
    PositionOccupiedError,
    UndoNotAvailableError,
)
from ....game_type import GameType
from ..common.result import (
    CellChange,
    GameOverReason,
    GameStatus,
    MoveResult,
    ResignResult,
    TimeoutResult,
)
from ..common.timeout import (
    PlaceMoveAction,
    SkipTurnAction,
    SkipTurnTimeoutPolicy,
    TimeoutPolicy,
    TimeoutPolicyError,
    TimeoutState,
)
from .rule import ForbiddenType, GomokuRule, RenjuRule


@dataclass(frozen=True)
class GomokuMove:
    x: int
    y: int
    color: Color
    sequence: int


@dataclass(frozen=True)
class UndoResult:
    undone: tuple[GomokuMove, ...]
    current_turn: Color


class GomokuGameEngine:
    """Own one Gomoku match, its rule strategy, and its timeout strategy."""

    def __init__(
        self,
        board_size: int = DEFAULT_BOARD_SIZE,
        win_length: int = DEFAULT_WIN_LENGTH,
        starting_color: Color = DEFAULT_STARTING_COLOR,
        rule: Optional[GomokuRule] = None,
        timeout_policy: Optional[TimeoutPolicy] = None,
        status: GameStatus = GameStatus.PLAYING,
    ) -> None:
        if board_size < 1:
            raise ValueError("board_size must be positive.")
        if win_length < 2 or win_length > board_size:
            raise ValueError("win_length must be between 2 and board_size.")
        if not isinstance(starting_color, Color):
            raise ValueError("starting_color must be a Color.")

        self._board_size = board_size
        self.rule = rule or RenjuRule(win_length)
        if self.rule.win_length > board_size:
            raise ValueError("The rule win_length cannot exceed board_size.")
        self.win_length = self.rule.win_length
        self.starting_color = starting_color
        self._timeout_policy = (
            timeout_policy
            if timeout_policy is not None
            else SkipTurnTimeoutPolicy()
        )

        self.board: Board = create_board(board_size)
        self._current_turn: Optional[Color] = starting_color
        self._status = status
        self._winner: Optional[Color] = None
        self._loser: Optional[Color] = None
        self._reason: Optional[GameOverReason] = None
        self._last_move: Optional[tuple[int, int]] = None
        self.move_count = 0
        self.move_history: list[GomokuMove] = []
        self.forbidden_moves: dict[tuple[int, int], ForbiddenType] = {}
        self._refresh_forbidden_moves()

    @classmethod
    def from_settings(
        cls,
        settings: GameSettings,
        *,
        rule: Optional[GomokuRule] = None,
        timeout_policy: Optional[TimeoutPolicy] = None,
        status: GameStatus = GameStatus.PLAYING,
    ) -> "GomokuGameEngine":
        if settings.game_type is not GameType.GOMOKU or settings.win_length is None:
            raise ValueError("GomokuGameEngine requires GOMOKU settings.")
        return cls(
            board_size=settings.board_size,
            win_length=settings.win_length,
            starting_color=settings.starting_color,
            rule=rule,
            timeout_policy=timeout_policy,
            status=status,
        )

    @property
    def game_type(self) -> GameType:
        return GameType.GOMOKU

    @property
    def settings(self) -> GameSettings:
        return GameSettings(
            board_size=self.board_size,
            win_length=self.win_length,
            starting_color=self.starting_color,
            game_type=self.game_type,
        )

    @property
    def board_size(self) -> int:
        return self._board_size

    @property
    def current_turn(self) -> Optional[Color]:
        return self._current_turn

    @property
    def status(self) -> GameStatus:
        return self._status

    @property
    def winner(self) -> Optional[Color]:
        return self._winner

    @property
    def loser(self) -> Optional[Color]:
        return self._loser

    @property
    def reason(self) -> Optional[GameOverReason]:
        return self._reason

    @property
    def last_move(self) -> Optional[tuple[int, int]]:
        return self._last_move

    @property
    def constrained_color(self) -> Optional[Color]:
        return self.rule.constrained_color(self.starting_color)

    @property
    def empty_count(self) -> int:
        return self.board_size * self.board_size - self.move_count

    def start(self) -> None:
        if self.status is GameStatus.FINISHED:
            raise GameAlreadyFinishedError()
        self._status = GameStatus.PLAYING
        if self._current_turn is None:
            self._current_turn = self.starting_color
        self._refresh_forbidden_moves()

    def suspend(self) -> None:
        if self.status is GameStatus.PLAYING:
            self._status = GameStatus.WAITING

    def reset(
        self,
        starting_color: Optional[Color] = None,
        status: GameStatus = GameStatus.PLAYING,
    ) -> None:
        if starting_color is not None:
            if not isinstance(starting_color, Color):
                raise ValueError("starting_color must be a Color.")
            self.starting_color = starting_color
        self.board = create_board(self.board_size)
        self._current_turn = self.starting_color
        self._status = status
        self._winner = None
        self._loser = None
        self._reason = None
        self._last_move = None
        self.move_count = 0
        self.move_history.clear()
        self._refresh_forbidden_moves()

    def board_snapshot(self) -> list[list[Optional[str]]]:
        return [[cell.value if cell else None for cell in row] for row in self.board]

    def stone_at(self, x: int, y: int) -> Optional[Color]:
        return self.board[y][x]

    def legal_moves(self, color: Color) -> tuple[tuple[int, int], ...]:
        if self.status is not GameStatus.PLAYING or color is not self.current_turn:
            return ()
        return tuple(
            (x, y)
            for y, row in enumerate(self.board)
            for x, cell in enumerate(row)
            if cell is None
            and self.rule.classify_forbidden(
                self.board, x, y, color, self.starting_color
            )
            is None
        )

    def validate_move(self, color: Color, x: object, y: object) -> None:
        if self.status is GameStatus.FINISHED:
            raise GameAlreadyFinishedError()
        if self.status is not GameStatus.PLAYING:
            raise GameNotStartedError()
        if color is not self.current_turn:
            raise NotYourTurnError()
        if not is_integer_coordinate(x) or not is_integer_coordinate(y):
            raise InvalidMoveError()
        px, py = cast(int, x), cast(int, y)
        if not in_bounds(self.board_size, px, py):
            raise OutOfRangeError(
                f"Coordinates must be within 0..{self.board_size - 1}."
            )
        if self.board[py][px] is not None:
            raise PositionOccupiedError()
        forbidden = self.rule.classify_forbidden(
            self.board, px, py, color, self.starting_color
        )
        if forbidden is not None:
            raise ForbiddenMoveError(forbidden, px, py)

    def make_move(self, color: Color, x: object, y: object) -> MoveResult:
        self.validate_move(color, x, y)
        px, py = cast(int, x), cast(int, y)

        self.board[py][px] = color
        self.move_count += 1
        self._last_move = (px, py)
        self.move_history.append(GomokuMove(px, py, color, self.move_count))

        verdict = self.rule.evaluate_move(
            self.board, px, py, color, self.starting_color
        )
        if verdict.win:
            self._finish(color, color.opponent, GameOverReason.LINE_COMPLETED)
        elif self.move_count == self.board_size * self.board_size:
            self._finish(None, None, GameOverReason.DRAW)
        else:
            self._current_turn = color.opponent
            self._refresh_forbidden_moves()
            if not self.legal_moves(self._current_turn):
                self._finish(
                    self._current_turn.opponent,
                    self._current_turn,
                    GameOverReason.NO_PLAYABLE_MOVE,
                )

        return MoveResult(
            x=px,
            y=py,
            color=color,
            next_turn=self.current_turn,
            status=self.status,
            winner=self.winner,
            loser=self.loser,
            reason=self.reason,
            changes=(CellChange(px, py, None, color),),
        )

    def handle_timeout(self) -> TimeoutResult:
        if self.status is not GameStatus.PLAYING or self.current_turn is None:
            raise GameNotStartedError("Timeout requires a game in progress.")
        timed_out = self.current_turn
        action = self._timeout_policy.select_action(
            TimeoutState(timed_out, self.legal_moves(timed_out))
        )
        if isinstance(action, SkipTurnAction):
            self._current_turn = timed_out.opponent
            self._refresh_forbidden_moves()
            return TimeoutResult(timed_out, self.current_turn)
        if isinstance(action, PlaceMoveAction):
            move = self.make_move(timed_out, action.x, action.y)
            return TimeoutResult(timed_out, self.current_turn, move)
        raise TimeoutPolicyError("The timeout policy returned an unsupported action.")

    def resign(self, color: Color) -> ResignResult:
        if self.status is not GameStatus.PLAYING:
            raise GameNotStartedError("Resignation requires a game in progress.")
        self._finish(color.opponent, color, GameOverReason.RESIGNATION)
        return ResignResult(self.game_type, color.opponent, color)

    def undo_moves(self, count: int, next_turn: Color) -> UndoResult:
        if self.status is not GameStatus.PLAYING:
            raise UndoNotAvailableError("Undo is available only while playing.")
        if count not in (1, 2) or count > len(self.move_history):
            raise UndoNotAvailableError()
        undone: list[GomokuMove] = []
        for _ in range(count):
            move = self.move_history.pop()
            self.board[move.y][move.x] = None
            undone.append(move)
        self.move_count -= count
        self._last_move = (
            (self.move_history[-1].x, self.move_history[-1].y)
            if self.move_history
            else None
        )
        self._current_turn = next_turn
        self._winner = None
        self._loser = None
        self._reason = None
        self._refresh_forbidden_moves()
        return UndoResult(tuple(undone), next_turn)

    def _refresh_forbidden_moves(self) -> None:
        if self.status is GameStatus.FINISHED:
            self.forbidden_moves = {}
            return
        self.forbidden_moves = self.rule.forbidden_points(
            self.board, self.starting_color
        )

    def _finish(
        self,
        winner: Optional[Color],
        loser: Optional[Color],
        reason: GameOverReason,
    ) -> None:
        self._winner = winner
        self._loser = loser
        self._reason = reason
        self._status = GameStatus.FINISHED
        self._current_turn = None
        self.forbidden_moves = {}
