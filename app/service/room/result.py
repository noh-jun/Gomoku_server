"""Domain results returned by RoomService operations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..game.common.result import MoveResult, TimeoutResult
from .model import RoomMember


@dataclass(frozen=True)
class JoinResult:
    member: RoomMember


@dataclass(frozen=True)
class LeaveResult:
    member: RoomMember
    game_suspended: bool


@dataclass(frozen=True)
class RoleChangeResult:
    member: RoomMember


@dataclass(frozen=True)
class ReadyResult:
    member: RoomMember
    ready_count: int
    required: int
    game_started: bool


@dataclass(frozen=True)
class MoveAccepted:
    room_id: str
    member: RoomMember
    move: MoveResult


@dataclass(frozen=True)
class TimeoutHandled:
    room_id: str
    result: TimeoutResult


@dataclass(frozen=True)
class RoomSnapshot:
    room_id: str
    room_name: str
    members: tuple[RoomMember, ...]
    ready_count: int
    current_turn: Optional[str]
    game_status: str
