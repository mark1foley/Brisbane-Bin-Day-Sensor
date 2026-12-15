"""Council data providers."""
from __future__ import annotations

from .base import KerbsideRecord, PropertyRecord, WasteProvider
from .brisbane import BrisbaneProvider
from .logan import LoganProvider
from .moreton_bay import MoretonBayProvider
from .toowoomba import ToowoombaProvider

# Order shown in the council dropdown.
PROVIDERS: dict[str, type[WasteProvider]] = {
    BrisbaneProvider.council_id: BrisbaneProvider,
    LoganProvider.council_id: LoganProvider,
    MoretonBayProvider.council_id: MoretonBayProvider,
    ToowoombaProvider.council_id: ToowoombaProvider,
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
