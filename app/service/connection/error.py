"""Errors exposed by the connection service contract."""


class ConnectionServiceError(Exception):
    """Base error for connection registry operations."""


class ConnectionCommunicationError(ConnectionServiceError):
    """A registered communication object could not send or receive."""


class ConnectionNotFoundError(ConnectionServiceError):
    """The requested connection identifier is not registered."""

    def __init__(self, connection_id: str) -> None:
        self.connection_id = connection_id
        super().__init__(f"Connection is not registered: {connection_id}")


class ConnectionRegistrationError(ConnectionServiceError):
    """A communication object cannot be registered."""
