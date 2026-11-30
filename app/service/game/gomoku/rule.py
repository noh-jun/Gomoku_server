"""Rules used by the independent Gomoku game service."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from ....board import Board, Color, DIRECTIONS, in_bounds

_OWN = "o"
_EMPTY = "."
_BLOCK = "x"
_WINDOW_RADIUS = 6
_CENTRE = _WINDOW_RADIUS


class ForbiddenType(str, Enum):
    DOUBLE_THREE = "DOUBLE_THREE"
    DOUBLE_FOUR = "DOUBLE_FOUR"
    OVERLINE = "OVERLINE"


@dataclass(frozen=True)
class RuleVerdict:
    win: bool = False


class GomokuRule(ABC):
    """Strategy for Gomoku victory and pre-move restrictions."""

    name = "gomoku_rule"

    def __init__(self, win_length: int = 5) -> None:
        if win_length < 2:
            raise ValueError("win_length must be at least 2.")
        self.win_length = win_length

    @abstractmethod
    def evaluate_move(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        starting_color: Color,
    ) -> RuleVerdict: ...

    def constrained_color(self, starting_color: Color) -> Optional[Color]:
        return None

    def classify_forbidden(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        starting_color: Color,
    ) -> Optional[ForbiddenType]:
        return None

    def forbidden_points(
        self, board: Board, starting_color: Color
    ) -> dict[tuple[int, int], ForbiddenType]:
        return {}

    def _line_window(
        self, board: Board, x: int, y: int, dx: int, dy: int, color: Color
    ) -> str:
        size = len(board)
        cells: list[str] = []
        for step in range(-_WINDOW_RADIUS, _WINDOW_RADIUS + 1):
            px, py = x + dx * step, y + dy * step
            if not in_bounds(size, px, py):
                cells.append(_BLOCK)
            elif board[py][px] is None:
                cells.append(_EMPTY)
            elif board[py][px] is color:
                cells.append(_OWN)
            else:
                cells.append(_BLOCK)
        return "".join(cells)

    def run_length(self, board: Board, x: int, y: int, color: Color) -> int:
        return max(
            _run_length(self._line_window(board, x, y, dx, dy, color), _CENTRE)
            for dx, dy in DIRECTIONS
        )


class FreeStyleRule(GomokuRule):
    name = "free_style"

    def evaluate_move(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        starting_color: Color,
    ) -> RuleVerdict:
        return RuleVerdict(self.run_length(board, x, y, color) >= self.win_length)


class RenjuRule(GomokuRule):
    """Renju restriction for the starting color and freestyle for its opponent."""

    name = "renju"
    MAX_RECURSION_DEPTH = 3

    def constrained_color(self, starting_color: Color) -> Optional[Color]:
        return starting_color

    def evaluate_move(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        starting_color: Color,
    ) -> RuleVerdict:
        if color is not starting_color:
            return RuleVerdict(self.run_length(board, x, y, color) >= self.win_length)
        return RuleVerdict(self._has_exact_line(board, x, y, color))

    def classify_forbidden(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        starting_color: Color,
    ) -> Optional[ForbiddenType]:
        if color is not starting_color:
            return None
        if not in_bounds(len(board), x, y) or board[y][x] is not None:
            return None
        board[y][x] = color
        try:
            return self._classify_placed(board, x, y, color)
        finally:
            board[y][x] = None

    def forbidden_points(
        self, board: Board, starting_color: Color
    ) -> dict[tuple[int, int], ForbiddenType]:
        result: dict[tuple[int, int], ForbiddenType] = {}
        for y, row in enumerate(board):
            for x, cell in enumerate(row):
                if cell is not None:
                    continue
                forbidden = self.classify_forbidden(
                    board, x, y, starting_color, starting_color
                )
                if forbidden is not None:
                    result[(x, y)] = forbidden
        return result

    def _has_overline(self, board: Board, x: int, y: int, color: Color) -> bool:
        return self.run_length(board, x, y, color) > self.win_length

    def _has_exact_line(self, board: Board, x: int, y: int, color: Color) -> bool:
        return any(
            _run_length(self._line_window(board, x, y, dx, dy, color), _CENTRE)
            == self.win_length
            for dx, dy in DIRECTIONS
        )

    def _classify_placed(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        depth: int = 0,
    ) -> Optional[ForbiddenType]:
        if self._has_overline(board, x, y, color):
            return ForbiddenType.OVERLINE
        if self._has_exact_line(board, x, y, color):
            return None
        if self._count_fours(board, x, y, color) >= 2:
            return ForbiddenType.DOUBLE_FOUR
        if self._count_open_threes(board, x, y, color, depth) >= 2:
            return ForbiddenType.DOUBLE_THREE
        return None

    def _count_fours(self, board: Board, x: int, y: int, color: Color) -> int:
        return sum(
            self._line_has_four(self._line_window(board, x, y, dx, dy, color))
            for dx, dy in DIRECTIONS
        )

    def _line_has_four(self, window: str) -> bool:
        for index, cell in enumerate(window):
            if cell != _EMPTY:
                continue
            completed = _replace_with_stone(window, index)
            if _run_length(completed, _CENTRE) == self.win_length:
                return True
        return False

    def _count_open_threes(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        depth: int,
    ) -> int:
        return sum(
            self._line_has_open_three(board, x, y, color, dx, dy, depth)
            for dx, dy in DIRECTIONS
        )

    def _line_has_open_three(
        self,
        board: Board,
        x: int,
        y: int,
        color: Color,
        dx: int,
        dy: int,
        depth: int,
    ) -> bool:
        window = self._line_window(board, x, y, dx, dy, color)
        for index, cell in enumerate(window):
            if cell != _EMPTY:
                continue
            candidate = _replace_with_stone(window, index)
            if not _is_open_straight_four(candidate, index, self.win_length):
                continue
            start, end = _run_bounds(candidate, index)
            if not start <= _CENTRE <= end:
                continue
            if self._probe_is_forbidden(board, x, y, dx, dy, index, color, depth):
                continue
            return True
        return False

    def _probe_is_forbidden(
        self,
        board: Board,
        x: int,
        y: int,
        dx: int,
        dy: int,
        index: int,
        color: Color,
        depth: int,
    ) -> bool:
        if depth >= self.MAX_RECURSION_DEPTH:
            return False
        offset = index - _CENTRE
        px, py = x + dx * offset, y + dy * offset
        if not in_bounds(len(board), px, py) or board[py][px] is not None:
            return False
        board[py][px] = color
        try:
            return self._classify_placed(board, px, py, color, depth + 1) is not None
        finally:
            board[py][px] = None


def _replace_with_stone(window: str, index: int) -> str:
    return window[:index] + _OWN + window[index + 1 :]


def _run_bounds(window: str, index: int) -> tuple[int, int]:
    start = index
    while start > 0 and window[start - 1] == _OWN:
        start -= 1
    end = index
    while end + 1 < len(window) and window[end + 1] == _OWN:
        end += 1
    return start, end


def _run_length(window: str, index: int) -> int:
    if window[index] != _OWN:
        return 0
    start, end = _run_bounds(window, index)
    return end - start + 1


def _is_open_straight_four(window: str, index: int, win_length: int) -> bool:
    start, end = _run_bounds(window, index)
    return (
        end - start + 1 == win_length - 1
        and start > 0
        and end + 1 < len(window)
        and window[start - 1] == _EMPTY
        and window[end + 1] == _EMPTY
    )
