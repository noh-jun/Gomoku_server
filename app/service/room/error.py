"""Errors raised by the independent room service."""


class RoomError(Exception):
    code = "ROOM_ERROR"


class InvalidMemberIdError(RoomError):
    code = "INVALID_MEMBER_ID"


class AlreadyInRoomError(RoomError):
    code = "ALREADY_IN_ROOM"


class MemberNotFoundError(RoomError):
    code = "MEMBER_NOT_FOUND"


class RoomFullError(RoomError):
    code = "ROOM_FULL"


class PlayerSeatsFullError(RoomError):
    code = "PLAYER_SEATS_FULL"


class PlayerRequiredError(RoomError):
    code = "PLAYER_REQUIRED"


class RoleChangeNotAvailableError(RoomError):
    code = "ROLE_CHANGE_NOT_AVAILABLE"


class ReadyNotAvailableError(RoomError):
    code = "READY_NOT_AVAILABLE"
