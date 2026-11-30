"""Timeout-policy construction and optional implementation swapping."""

from collections.abc import Callable

from .policy import (
    RandomLegalMoveTimeoutPolicy,
    SkipTurnTimeoutPolicy,
    TimeoutPolicy,
    TimeoutPolicyError,
)

TimeoutPolicyFactory = Callable[[], TimeoutPolicy]


class TimeoutPolicyRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, TimeoutPolicyFactory] = {}

    def register(
        self,
        name: str,
        factory: TimeoutPolicyFactory,
        *,
        replace: bool = False,
    ) -> None:
        key = self._normalize(name)
        if key in self._factories and not replace:
            raise TimeoutPolicyError(f"Timeout policy {key!r} is already registered.")
        self._factories[key] = factory

    def create(self, name: str | None) -> TimeoutPolicy | None:
        if name is None:
            return None
        key = self._normalize(name)
        try:
            return self._factories[key]()
        except KeyError as exc:
            raise TimeoutPolicyError(f"Unknown timeout policy: {key!r}.") from exc

    @property
    def names(self) -> tuple[str, ...]:
        return tuple(self._factories)

    @staticmethod
    def _normalize(name: str) -> str:
        if not isinstance(name, str) or not name.strip():
            raise TimeoutPolicyError("Timeout policy name must be a non-empty string.")
        return name.strip().upper()


def default_timeout_policy_registry() -> TimeoutPolicyRegistry:
    registry = TimeoutPolicyRegistry()
    registry.register("SKIP_TURN", SkipTurnTimeoutPolicy)
    registry.register("RANDOM_LEGAL_MOVE", RandomLegalMoveTimeoutPolicy)
    return registry
