"""Connection lifecycle values published to observers."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ConnectionState(str, Enum):
    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"


class ConnectionStateChangeReason(str, Enum):
    REGISTERED = "REGISTERED"
    RECEIVE_FAILURE = "RECEIVE_FAILURE"
    SEND_FAILURE = "SEND_FAILURE"
    EXPLICIT_DISCONNECT = "EXPLICIT_DISCONNECT"
    SERVER_SHUTDOWN = "SERVER_SHUTDOWN"


@dataclass(frozen=True)
class ConnectionStateChanged:
    """One immutable connection state notification."""

    connection_id: str
    state: ConnectionState
    reason: ConnectionStateChangeReason
