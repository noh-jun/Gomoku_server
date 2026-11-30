"""Room-owned member state without transport objects."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from ...board import Color


class MemberRole(str, Enum):
    PLAYER = "PLAYER"
    OBSERVER = "OBSERVER"


@dataclass(frozen=True)
class RoomMember:
    member_id: str
    role: MemberRole
    color: Optional[Color] = None
    ready: bool = False
