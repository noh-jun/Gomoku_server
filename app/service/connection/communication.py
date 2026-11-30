"""Transport-independent contract required by ConnectionService."""

from __future__ import annotations

from typing import Protocol


class ConnectionCommunication(Protocol):
    """One accepted, bidirectional text connection."""

    @property
    def is_connected(self) -> bool: ...

    async def receive(self) -> str: ...

    async def send(self, data: str) -> None: ...

    async def close(
        self,
        code: int = 1000,
        reason: str | None = None,
    ) -> None: ...
