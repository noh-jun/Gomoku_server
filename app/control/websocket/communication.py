"""Control-side communication over one server-side WebSocket connection.

This module owns only WebSocket lifecycle and text frame transport. It does
not assign connection identifiers, retain multiple connections, interpret
protocol messages, serialize JSON, or choose message recipients.
"""

from __future__ import annotations

import asyncio
from typing import Final

from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from ...service.connection.error import ConnectionCommunicationError


_SOCKET_FAILURES: Final[tuple[type[BaseException], ...]] = (
    WebSocketDisconnect,
    RuntimeError,
    ConnectionError,
    OSError,
)


class WebSocketCommunicationError(ConnectionCommunicationError):
    """Base error raised by the WebSocket communication layer."""


class WebSocketNotConnectedError(WebSocketCommunicationError):
    """Raised when communication is attempted before accept or after close."""


class WebSocketDisconnectedError(WebSocketCommunicationError):
    """Raised when the remote endpoint disconnects or the socket becomes unusable."""

    def __init__(self, code: int = 1006, reason: str | None = None) -> None:
        self.code = code
        self.reason = reason
        detail = f"WebSocket disconnected with code {code}."
        if reason:
            detail = f"{detail} {reason}"
        super().__init__(detail)


class WebSocketFrameError(WebSocketCommunicationError):
    """Raised when a received application frame cannot be represented as text."""


class WebSocketCommunication:
    """Provide bidirectional text communication over one WebSocket.

    One instance wraps exactly one FastAPI/Starlette ``WebSocket``. Concurrent
    callers are serialized independently for sending and receiving; sending
    and receiving may still proceed at the same time because WebSocket is
    bidirectional.
    """

    def __init__(self, websocket: WebSocket) -> None:
        if not isinstance(websocket, WebSocket):
            raise TypeError("websocket must be a WebSocket instance.")
        self._websocket = websocket
        self._accepted = False
        self._closed = False
        self._send_lock = asyncio.Lock()
        self._receive_lock = asyncio.Lock()

    @property
    def is_connected(self) -> bool:
        """Whether this connection is currently available for communication."""

        return (
            self._accepted
            and not self._closed
            and self._websocket.application_state is WebSocketState.CONNECTED
            and self._websocket.client_state is WebSocketState.CONNECTED
        )

    async def accept(self) -> None:
        """Accept the pending WebSocket connection exactly once."""

        if self._accepted:
            raise WebSocketCommunicationError(
                "The WebSocket connection has already been accepted."
            )
        if self._closed:
            raise WebSocketNotConnectedError(
                "A closed WebSocket connection cannot be accepted."
            )
        try:
            await self._websocket.accept()
        except _SOCKET_FAILURES as exc:
            self._closed = True
            raise WebSocketDisconnectedError() from exc
        self._accepted = True

    async def receive(self) -> str:
        """Receive one text message.

        Text frames are returned unchanged. Binary frames are accepted only
        when their payload is valid UTF-8. Protocol parsing belongs to the
        caller.
        """

        self._require_connected()
        async with self._receive_lock:
            self._require_connected()
            try:
                frame = await self._websocket.receive()
            except _SOCKET_FAILURES as exc:
                self._closed = True
                if isinstance(exc, WebSocketDisconnect):
                    raise WebSocketDisconnectedError(exc.code, exc.reason) from exc
                raise WebSocketDisconnectedError() from exc

            frame_type = frame.get("type")
            if frame_type == "websocket.disconnect":
                self._closed = True
                raise WebSocketDisconnectedError(
                    int(frame.get("code", 1000)), frame.get("reason")
                )

            text = frame.get("text")
            if text is not None:
                return text

            binary = frame.get("bytes")
            if binary is not None:
                try:
                    return binary.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise WebSocketFrameError(
                        "A binary WebSocket frame must contain valid UTF-8."
                    ) from exc

            raise WebSocketFrameError(
                "The WebSocket frame does not contain a text or binary payload."
            )

    async def send(self, data: str) -> None:
        """Send one text frame without interpreting or serializing its content."""

        if not isinstance(data, str):
            raise TypeError("data must be a string.")
        self._require_connected()
        async with self._send_lock:
            self._require_connected()
            try:
                await self._websocket.send_text(data)
            except _SOCKET_FAILURES as exc:
                self._closed = True
                if isinstance(exc, WebSocketDisconnect):
                    raise WebSocketDisconnectedError(exc.code, exc.reason) from exc
                raise WebSocketDisconnectedError() from exc

    async def close(self, code: int = 1000, reason: str | None = None) -> None:
        """Close an accepted connection; repeated calls have no effect."""

        if self._closed:
            return
        if not self._accepted:
            raise WebSocketNotConnectedError(
                "The WebSocket connection has not been accepted."
            )

        async with self._send_lock:
            if self._closed:
                return
            try:
                if reason is None:
                    await self._websocket.close(code=code)
                else:
                    await self._websocket.close(code=code, reason=reason)
            except _SOCKET_FAILURES as exc:
                raise WebSocketDisconnectedError(code, reason) from exc
            finally:
                self._closed = True

    def _require_connected(self) -> None:
        if not self.is_connected:
            raise WebSocketNotConnectedError(
                "The WebSocket connection is not connected."
            )
