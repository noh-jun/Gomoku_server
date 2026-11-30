"""Immutable results returned by connection delivery operations."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DeliveryResult:
    """Connection identifiers grouped by delivery outcome."""

    delivered: tuple[str, ...]
    failed: tuple[str, ...]
