"""WebSocket control implementation."""

from .communication import (
    WebSocketCommunication,
    WebSocketCommunicationError,
    WebSocketDisconnectedError,
    WebSocketFrameError,
    WebSocketNotConnectedError,
)

__all__ = [
    "WebSocketCommunication",
    "WebSocketCommunicationError",
    "WebSocketDisconnectedError",
    "WebSocketFrameError",
    "WebSocketNotConnectedError",
]
