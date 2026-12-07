"""Council data providers."""
from __future__ import annotations

from .base import KerbsideRecord, PropertyRecord, WasteProvider
from .brisbane import BrisbaneProvider

PROVIDERS: dict[str, type[WasteProvider]] = {
    BrisbaneProvider.council_id: BrisbaneProvider,
}


def get_provider(council_id: str) -> WasteProvider:
    """Return a provider instance for a council id."""
    try:
        return PROVIDERS[council_id]()
    except KeyError as err:
        raise ValueError(f"Unknown council: {council_id}") from err


__all__ = [
    "PROVIDERS",
    "get_provider",
    "KerbsideRecord",
    "PropertyRecord",
    "WasteProvider",
]
