"""Connection registration and lifecycle service."""

from .communication import ConnectionCommunication
from .error import (
    ConnectionCommunicationError,
    ConnectionNotFoundError,
    ConnectionRegistrationError,
    ConnectionServiceError,
)
from .result import DeliveryResult
from .observer import ConnectionStateObserver
from .service import ConnectionService
from .state import (
    ConnectionState,
    ConnectionStateChanged,
    ConnectionStateChangeReason,
)

__all__ = [
    "ConnectionCommunication",
    "ConnectionCommunicationError",
    "ConnectionNotFoundError",
    "ConnectionRegistrationError",
    "ConnectionServiceError",
    "ConnectionState",
    "ConnectionStateChanged",
    "ConnectionStateChangeReason",
    "ConnectionStateObserver",
    "ConnectionService",
    "DeliveryResult",
]
