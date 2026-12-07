"""Base class shared by all council data providers.

A provider hides everything council-specific: which API to call, what the
fields are called, how collection days are written and how the recycle week
is worked out. The config flow and the sensors only talk to this interface.

All methods are blocking (they use ``requests``) and must be run in an
executor job.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class KerbsideRecord:
    """Next kerbside (large item) collection for a property."""

    collection_date: str     # ISO 8601
    on_footpath_date: str    # ISO 8601 – when items may be put out


@dataclass(frozen=True)
class PropertyRecord:
    """Normalised collection details for one property."""

    key: str                 # Value stored in the config entry
    suburb: str
    street: str
    house_number: str
    collection_day: str      # As published by the council (for display)
    weekday: int             # 0 = Monday … 6 = Sunday
    recycle_anchor: date     # Any date in a known recycling week
    zone: str | None = None  # Council collection zone, if published
    kerbside: KerbsideRecord | None = None  # Set when it comes in the same record


def week_monday(day: date) -> date:
    """Return the Monday of the week containing ``day``."""
    return day - timedelta(days=day.weekday())


def house_sort_key(label: str):
    """Sort house numbers naturally: 2 before 10, 10 before 10A."""
    digits = ""
    for ch in label:
        if not ch.isdigit():
            break
        digits += ch
    return (int(digits) if digits else 10**9, label)


class WasteProvider(ABC):
    """Interface every council provider implements."""

    #: Short id stored in the config entry (CONF_COUNCIL).
    council_id: str
    #: Name shown in the config flow.
    name: str
    #: Prefix for entity unique ids. Empty for Brisbane so existing
    #: installs keep their unique ids.
    unique_id_prefix: str = ""
    #: Whether the council publishes a kerbside collection schedule.
    supports_kerbside: bool = False
    #: Default sensor name for new entries.
    default_sensor_name: str = "Bin Day"

    # ── Config flow ──────────────────────────────────────────────────────

    @abstractmethod
    def fetch_suburbs(self) -> list[str]:
        """Return the suburbs the council publishes, sorted."""

    @abstractmethod
    def fetch_streets(self, suburb: str) -> list[str]:
        """Return the streets in a suburb, sorted."""

    @abstractmethod
    def fetch_house_numbers(self, suburb: str, street: str) -> dict[str, str]:
        """Return {house number label: property key} for a street."""

    # ── Sensor updates ───────────────────────────────────────────────────

    @abstractmethod
    def fetch_property(self, key: str) -> PropertyRecord:
        """Return collection details for a stored property key.

        Raises ValueError if the council returns no record.
        """

    def is_recycle_week(self, record: PropertyRecord, week_start: date) -> bool:
        """Return True if the week starting ``week_start`` (a Monday) is a
        recycling week. Recycling is fortnightly, so it is a recycle week
        when it is an even number of weeks from the anchor week."""
        weeks = (week_start - week_monday(record.recycle_anchor)).days // 7
        return weeks % 2 == 0

    def fetch_kerbside(self, record: PropertyRecord) -> KerbsideRecord | None:
        """Return the next kerbside collection, or None if unavailable.

        The default returns whatever came with the property record.
        """
        return record.kerbside
