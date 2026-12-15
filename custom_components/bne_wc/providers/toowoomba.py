"""Toowoomba Regional Council.

Data: "TRC Waste Service Days" (layer 1 of the External_Community_BinDaysProposed
map service) on Council's ArcGIS Server, maps.tr.qld.gov.au. This is the data
behind Council's waste collection day search. One row per land parcel,
identified by lot and plan (LP).

Fields: Garbage is the collection day as a number (1 = Monday … 5 = Friday) and
RecycleBin is the recycling week ("1" or "2").

Recycling week: the layer also shows the current week (CurrentWeekText) and what
each property puts out in it (WeekDescription). For the week 14–18 December
2026 it showed "Recycle" for RecycleBin 1 and "Greenwaste" for RecycleBin 2, so
Week 1 is the week of Monday 14 December 2026. Checked against Council's search
for 6 Ruth Street, Centenary Heights (Thursday, Week 1): General & Recycle,
Thursday 17/12/2026.

Kerbside: Council does not appear to run a scheduled kerbside large item
collection, so there is no kerbside sensor.
"""
from __future__ import annotations

import re
from datetime import date

from .arcgis import ArcGisCouncil, ArcGisProvider, escape
from .base import house_sort_key

TOOWOOMBA = ArcGisCouncil(
    council_id="toowoomba",
    name="Toowoomba Regional Council",
    unique_id_prefix="trc_",
    default_sensor_name="Toowoomba Bin Day",
    url=(
        "https://maps.tr.qld.gov.au/arcgis/rest/services/External"
        "/External_Community_BinDaysProposed/MapServer/1"
    ),
    suburb_field="Suburb",
    street_field="ADDRESS",            # Street and house number share ADDRESS
    house_field="ADDRESS",
    day_field="Garbage",               # "1" (Monday) … "5" (Friday)
    week_field="RecycleBin",           # "1" / "2"
    key_fields=("LP",),                # e.g. "RP34897/26"
    week1_anchor=date(2026, 12, 14),   # From Council's data (see above)
    extra_where="Suburb <> '' AND ADDRESS IS NOT NULL AND ADDRESS <> ''",
)

# "6 Ruth Street" → ("6", "Ruth Street"); "522-544 West Street" → ("522-544", "West Street")
ADDRESS_RE = re.compile(r"^\s*(\d[\w/-]*)\s+(.+?)\s*$")


def split_address(address: str) -> tuple[str, str] | None:
    """Return (house number, street), or None if the address has no house number."""
    match = ADDRESS_RE.match(address or "")
    return (match.group(1), match.group(2)) if match else None


class ToowoombaProvider(ArcGisProvider):
    """Toowoomba Regional Council."""

    council_id = TOOWOOMBA.council_id
    name = TOOWOOMBA.name

    def __init__(self) -> None:
        super().__init__(TOOWOOMBA)

    def fetch_streets(self, suburb: str) -> list[str]:
        rows = self._distinct(
            "ADDRESS", f"Suburb = '{escape(suburb)}'", context="Street list"
        )
        streets = {parts[1] for r in rows if (parts := split_address(r.get("ADDRESS")))}
        return sorted(streets)

    def fetch_house_numbers(self, suburb: str, street: str) -> dict[str, str]:
        rows = self._distinct(
            "ADDRESS,LP",
            f"Suburb = '{escape(suburb)}' AND ADDRESS LIKE '% {escape(street)}'",
            context="House number list",
        )
        houses: dict[str, str] = {}
        for row in rows:
            parts = split_address(row.get("ADDRESS"))
            # The LIKE can also match longer street names, so compare exactly.
            if parts and parts[1] == street and row.get("LP"):
                houses.setdefault(parts[0], str(row["LP"]).strip())
        return dict(sorted(houses.items(), key=lambda item: house_sort_key(item[0])))

    def _street_and_house(self, row: dict) -> tuple[str, str]:
        parts = split_address(row.get("ADDRESS"))
        if parts:
            return parts[1], parts[0]
        return row.get("ADDRESS") or "", ""
