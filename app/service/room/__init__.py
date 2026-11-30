"""Communication-independent room service."""

from .error import (
    AlreadyInRoomError,
    MemberNotFoundError,
    PlayerRequiredError,
    PlayerSeatsFullError,
    ReadyNotAvailableError,
    RoleChangeNotAvailableError,
    RoomError,
    RoomFullError,
)
from .model import MemberRole, RoomMember
from .service import RoomService

__all__ = [
    "AlreadyInRoomError",
    "MemberNotFoundError",
    "MemberRole",
    "PlayerRequiredError",
    "PlayerSeatsFullError",
    "ReadyNotAvailableError",
    "RoleChangeNotAvailableError",
    "RoomError",
    "RoomFullError",
    "RoomMember",
    "RoomService",
]
