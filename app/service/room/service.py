"""Room orchestration independent of WebSocket, JSON, and timers."""

from __future__ import annotations

import asyncio

from ...board import Color
from ..game.common.engine import GameEngine
from ..game.common.result import GameStatus
from .error import (
    AlreadyInRoomError,
    InvalidMemberIdError,
    MemberNotFoundError,
    PlayerRequiredError,
    PlayerSeatsFullError,
    ReadyNotAvailableError,
    RoleChangeNotAvailableError,
    RoomFullError,
)
from .model import MemberRole, RoomMember
from .result import (
    JoinResult,
    LeaveResult,
    MoveAccepted,
    ReadyResult,
    RoleChangeResult,
    RoomSnapshot,
    TimeoutHandled,
)

MAX_PLAYERS = 2
MAX_MEMBERS = 99


class RoomService:
    """Own room membership and serialize access to one injected GameEngine."""

    def __init__(
        self,
        room_id: str,
        room_name: str,
        game_engine: GameEngine,
        *,
        max_members: int = MAX_MEMBERS,
    ) -> None:
        self.room_id = self._validated_identifier(room_id, "room_id")
        self.room_name = self._validated_identifier(room_name, "room_name")
        if max_members < MAX_PLAYERS:
            raise ValueError(f"max_members must be at least {MAX_PLAYERS}.")
        self.max_members = max_members
        self.game_engine = game_engine
        self._members: dict[str, RoomMember] = {}
        self._member_order: list[str] = []
        self._ready_members: set[str] = set()
        self._lock = asyncio.Lock()

        # A room owns match activation. An injected engine cannot remain live
        # before two room players explicitly become ready.
        self.game_engine.suspend()

    @property
    def members(self) -> tuple[RoomMember, ...]:
        return tuple(self._members[member_id] for member_id in self._member_order)

    @property
    def players(self) -> tuple[RoomMember, ...]:
        return tuple(
            member for member in self.members if member.role is MemberRole.PLAYER
        )

    @property
    def observers(self) -> tuple[RoomMember, ...]:
        return tuple(
            member for member in self.members if member.role is MemberRole.OBSERVER
        )

    @property
    def players_full(self) -> bool:
        return len(self.players) == MAX_PLAYERS

    async def join(
        self,
        member_id: str,
        role: MemberRole = MemberRole.OBSERVER,
    ) -> JoinResult:
        member_id = self._validated_identifier(member_id, "member_id")
        if not isinstance(role, MemberRole):
            raise ValueError("role must be a MemberRole.")
        async with self._lock:
            if member_id in self._members:
                raise AlreadyInRoomError(member_id)
            if len(self._members) >= self.max_members:
                raise RoomFullError(self.room_id)
            color = self._next_available_color() if role is MemberRole.PLAYER else None
            member = RoomMember(member_id, role, color)
            self._members[member_id] = member
            self._member_order.append(member_id)
            return JoinResult(member)

    async def leave(self, member_id: str) -> LeaveResult:
        async with self._lock:
            member = self._required_member(member_id)
            was_playing = (
                member.role is MemberRole.PLAYER
                and self.game_engine.status is GameStatus.PLAYING
            )
            if was_playing:
                self.game_engine.suspend()
            self._ready_members.clear()
            self._members.pop(member_id)
            self._member_order.remove(member_id)
            self._synchronize_ready_flags()
            return LeaveResult(member, was_playing)

    async def become_player(self, member_id: str) -> RoleChangeResult:
        async with self._lock:
            self._require_role_change_available()
            member = self._required_member(member_id)
            if member.role is MemberRole.PLAYER:
                return RoleChangeResult(member)
            color = self._next_available_color()
            changed = RoomMember(member_id, MemberRole.PLAYER, color)
            self._members[member_id] = changed
            return RoleChangeResult(changed)

    async def become_observer(self, member_id: str) -> RoleChangeResult:
        async with self._lock:
            self._require_role_change_available()
            member = self._required_member(member_id)
            if member.role is MemberRole.OBSERVER:
                return RoleChangeResult(member)
            self._ready_members.discard(member_id)
            changed = RoomMember(member_id, MemberRole.OBSERVER)
            self._members[member_id] = changed
            self._synchronize_ready_flags()
            return RoleChangeResult(changed)

    async def ready(self, member_id: str) -> ReadyResult:
        async with self._lock:
            member = self._required_player(member_id)
            if not self.players_full or self.game_engine.status is GameStatus.PLAYING:
                raise ReadyNotAvailableError(member_id)

            if self.game_engine.status is GameStatus.FINISHED:
                self.game_engine.reset(status=GameStatus.WAITING)
                self._ready_members.clear()

            self._ready_members.add(member_id)
            self._synchronize_ready_flags()
            game_started = len(self._ready_members) == MAX_PLAYERS
            if game_started:
                self.game_engine.start()
                self._ready_members.clear()
                self._synchronize_ready_flags()
            return ReadyResult(
                self._members[member_id],
                MAX_PLAYERS if game_started else len(self._ready_members),
                MAX_PLAYERS,
                game_started,
            )

    async def make_move(
        self, member_id: str, x: object, y: object
    ) -> MoveAccepted:
        async with self._lock:
            member = self._required_player(member_id)
            color = member.color
            assert color is not None
            move = self.game_engine.make_move(color, x, y)
            if move.is_game_over:
                self._ready_members.clear()
                self._synchronize_ready_flags()
            return MoveAccepted(self.room_id, member, move)

    async def handle_timeout(self) -> TimeoutHandled:
        """Apply an already-detected timeout; timer ownership stays in Control."""

        async with self._lock:
            result = self.game_engine.handle_timeout()
            if result.automatic_move is not None and result.automatic_move.is_game_over:
                self._ready_members.clear()
                self._synchronize_ready_flags()
            return TimeoutHandled(self.room_id, result)

    async def snapshot(self) -> RoomSnapshot:
        async with self._lock:
            turn = self.game_engine.current_turn
            return RoomSnapshot(
                room_id=self.room_id,
                room_name=self.room_name,
                members=self.members,
                ready_count=len(self._ready_members),
                current_turn=turn.value if turn else None,
                game_status=self.game_engine.status.value,
            )

    def _next_available_color(self) -> Color:
        used = {member.color for member in self.players}
        for color in (
            self.game_engine.settings.starting_color,
            self.game_engine.settings.starting_color.opponent,
        ):
            if color not in used:
                return color
        raise PlayerSeatsFullError(self.room_id)

    def _required_member(self, member_id: str) -> RoomMember:
        member_id = self._validated_identifier(member_id, "member_id")
        try:
            return self._members[member_id]
        except KeyError as exc:
            raise MemberNotFoundError(member_id) from exc

    def _required_player(self, member_id: str) -> RoomMember:
        member = self._required_member(member_id)
        if member.role is not MemberRole.PLAYER or member.color is None:
            raise PlayerRequiredError(member_id)
        return member

    def _require_role_change_available(self) -> None:
        if self.game_engine.status is GameStatus.PLAYING:
            raise RoleChangeNotAvailableError(self.room_id)

    def _synchronize_ready_flags(self) -> None:
        for member_id, member in tuple(self._members.items()):
            ready = member_id in self._ready_members
            if member.ready != ready:
                self._members[member_id] = RoomMember(
                    member.member_id,
                    member.role,
                    member.color,
                    ready,
                )

    @staticmethod
    def _validated_identifier(value: str, field_name: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise InvalidMemberIdError(f"{field_name} must be a non-empty string.")
        return value.strip()
