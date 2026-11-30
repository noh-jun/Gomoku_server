"""Observer contract for connection state changes."""

from __future__ import annotations

from typing import Protocol

from .state import ConnectionStateChanged


class ConnectionStateObserver(Protocol):
    """Receive connection lifecycle events from ConnectionService."""

    async def on_connection_state_changed(
        self,
        event: ConnectionStateChanged,
    ) -> None: ...
