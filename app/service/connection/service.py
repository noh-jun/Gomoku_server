"""Registry and lifecycle service for active client connections."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterable
from typing import Optional
from uuid import uuid4

from .communication import ConnectionCommunication
from .error import (
    ConnectionCommunicationError,
    ConnectionNotFoundError,
    ConnectionRegistrationError,
)
from .result import DeliveryResult
from .observer import ConnectionStateObserver
from .state import (
    ConnectionState,
    ConnectionStateChanged,
    ConnectionStateChangeReason,
)


ConnectionIdFactory = Callable[[], str]
logger = logging.getLogger(__name__)


class ConnectionService:
    """Own connection identifiers and registered communication lifecycles.

    The service does not know which account, room, player, or protocol message
    belongs to a connection. Callers select target connection identifiers.
    """

    def __init__(
        self,
        connection_id_factory: Optional[ConnectionIdFactory] = None,
    ) -> None:
        self._connection_id_factory = connection_id_factory or self._new_connection_id
        self._connections: dict[str, ConnectionCommunication] = {}
        self._observers: list[ConnectionStateObserver] = []
        self._registry_lock = asyncio.Lock()

    @property
    def connection_count(self) -> int:
        return len(self._connections)

    @property
    def connection_ids(self) -> tuple[str, ...]:
        """Return a stable snapshot without exposing the mutable registry."""

        return tuple(self._connections)

    def contains(self, connection_id: str) -> bool:
        return connection_id in self._connections

    def get(self, connection_id: str) -> Optional[ConnectionCommunication]:
        return self._connections.get(connection_id)

    def add_observer(self, observer: ConnectionStateObserver) -> None:
        """Register an observer once, preserving registration order."""

        if any(current is observer for current in self._observers):
            return
        self._observers.append(observer)

    def remove_observer(self, observer: ConnectionStateObserver) -> bool:
        """Remove an observer by identity and report whether it was registered."""

        for index, current in enumerate(self._observers):
            if current is observer:
                self._observers.pop(index)
                return True
        return False

    async def register(self, communication: ConnectionCommunication) -> str:
        """Assign an internal identifier to one already-accepted connection."""

        if not communication.is_connected:
            raise ConnectionRegistrationError(
                "Only a connected communication object can be registered."
            )

        async with self._registry_lock:
            if any(current is communication for current in self._connections.values()):
                raise ConnectionRegistrationError(
                    "The communication object is already registered."
                )
            connection_id = self._create_unique_connection_id()
            self._connections[connection_id] = communication
        await self._notify_state_changed(
            ConnectionStateChanged(
                connection_id,
                ConnectionState.CONNECTED,
                ConnectionStateChangeReason.REGISTERED,
            )
        )
        return connection_id

    async def receive(self, connection_id: str) -> str:
        """Receive one text message from a registered connection."""

        communication = self._required_connection(connection_id)
        try:
            return await communication.receive()
        except ConnectionCommunicationError:
            if not communication.is_connected:
                await self._remove_if_same(
                    connection_id,
                    communication,
                    ConnectionStateChangeReason.RECEIVE_FAILURE,
                )
            raise

    async def send(self, connection_id: str, data: str) -> bool:
        """Send text to one connection and report whether it was delivered."""

        communication = self._connections.get(connection_id)
        if communication is None:
            return False
        if not communication.is_connected:
            await self._remove_if_same(
                connection_id,
                communication,
                ConnectionStateChangeReason.SEND_FAILURE,
            )
            return False
        try:
            await communication.send(data)
        except ConnectionCommunicationError:
            if not communication.is_connected:
                await self._remove_if_same(
                    connection_id,
                    communication,
                    ConnectionStateChangeReason.SEND_FAILURE,
                )
            return False
        return True

    async def send_many(
        self,
        connection_ids: Iterable[str],
        data: str,
    ) -> DeliveryResult:
        """Send the same text to the explicitly supplied connections."""

        targets = tuple(dict.fromkeys(connection_ids))
        outcomes = await asyncio.gather(
            *(self.send(connection_id, data) for connection_id in targets)
        )
        delivered = tuple(
            connection_id
            for connection_id, succeeded in zip(targets, outcomes)
            if succeeded
        )
        failed = tuple(
            connection_id
            for connection_id, succeeded in zip(targets, outcomes)
            if not succeeded
        )
        return DeliveryResult(delivered, failed)

    async def disconnect(
        self,
        connection_id: str,
        *,
        code: int = 1000,
        reason: str | None = None,
    ) -> bool:
        """Unregister and close one connection; return whether it existed."""

        async with self._registry_lock:
            communication = self._connections.pop(connection_id, None)
        if communication is None:
            return False
        if communication.is_connected:
            try:
                await communication.close(code=code, reason=reason)
            except ConnectionCommunicationError:
                pass
        await self._notify_state_changed(
            ConnectionStateChanged(
                connection_id,
                ConnectionState.DISCONNECTED,
                ConnectionStateChangeReason.EXPLICIT_DISCONNECT,
            )
        )
        return True

    async def close_all(
        self,
        *,
        code: int = 1001,
        reason: str | None = None,
    ) -> tuple[str, ...]:
        """Unregister every connection, close each one, and return close failures."""

        async with self._registry_lock:
            connections = tuple(self._connections.items())
            self._connections.clear()

        async def close_one(
            connection_id: str,
            communication: ConnectionCommunication,
        ) -> Optional[str]:
            if not communication.is_connected:
                return None
            try:
                await communication.close(code=code, reason=reason)
            except ConnectionCommunicationError:
                return connection_id
            return None

        outcomes = await asyncio.gather(
            *(close_one(connection_id, communication)
              for connection_id, communication in connections)
        )
        for connection_id, _ in connections:
            await self._notify_state_changed(
                ConnectionStateChanged(
                    connection_id,
                    ConnectionState.DISCONNECTED,
                    ConnectionStateChangeReason.SERVER_SHUTDOWN,
                )
            )
        return tuple(connection_id for connection_id in outcomes if connection_id)

    def _required_connection(self, connection_id: str) -> ConnectionCommunication:
        communication = self._connections.get(connection_id)
        if communication is None:
            raise ConnectionNotFoundError(connection_id)
        return communication

    async def _remove_if_same(
        self,
        connection_id: str,
        communication: ConnectionCommunication,
        reason: ConnectionStateChangeReason,
    ) -> None:
        removed = False
        async with self._registry_lock:
            if self._connections.get(connection_id) is communication:
                self._connections.pop(connection_id, None)
                removed = True
        if removed:
            await self._notify_state_changed(
                ConnectionStateChanged(
                    connection_id,
                    ConnectionState.DISCONNECTED,
                    reason,
                )
            )

    async def _notify_state_changed(self, event: ConnectionStateChanged) -> None:
        """Notify a snapshot of observers without exposing registry locks."""

        for observer in tuple(self._observers):
            try:
                await observer.on_connection_state_changed(event)
            except Exception:
                logger.exception(
                    "Connection observer failed for %s (%s)",
                    event.connection_id,
                    event.state.value,
                )

    def _create_unique_connection_id(self) -> str:
        for _ in range(100):
            connection_id = self._connection_id_factory()
            if not isinstance(connection_id, str) or not connection_id:
                raise ConnectionRegistrationError(
                    "The connection ID factory must return a non-empty string."
                )
            if connection_id not in self._connections:
                return connection_id
        raise ConnectionRegistrationError(
            "A unique connection ID could not be generated."
        )

    @staticmethod
    def _new_connection_id() -> str:
        return uuid4().hex
