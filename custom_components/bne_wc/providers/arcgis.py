"""Generic provider for councils that publish waste data as an ArcGIS feature layer.

Each council is described by an ``ArcGisCouncil`` config (see logan.py,
moreton_bay.py). The ArcGIS REST query API is the same for ArcGIS Online and
self-hosted ArcGIS Server, so only the config differs between councils.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta

import requests

from .base import PropertyRecord, WasteProvider, house_sort_key

_LOGGER = logging.getLogger(__name__)

TIMEOUT = 15

WEEKDAYS = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4, "SAT": 5, "SUN": 6}


@dataclass(frozen=True)
class ArcGisCouncil:
    """Everything that differs between ArcGIS councils."""

    council_id: str
    name: str
    unique_id_prefix: str
    default_sensor_name: str
    url: str                  # Layer URL (…/FeatureServer/<n>)
    suburb_field: str
    street_field: str
    house_field: str
    day_field: str            # e.g. "TUE" or "FRIDAY"
    week_field: str           # "Week 1" / "WEEK 2" etc.
    key_fields: tuple[str, ...]   # Stored key; joined with "/" if more than one
    week1_anchor: date        # A Monday–Saturday date in a week the council calls
                              # "Week 1" (weeks are worked in Monday-to-Sunday)
    extra_where: str | None = None  # Rows to exclude from every query


def escape(value: str) -> str:
    """Escape a value for an ArcGIS SQL where clause."""
    return str(value).replace("'", "''")


class ArcGisProvider(WasteProvider):
    """A council whose waste data is an ArcGIS feature layer."""

    def __init__(self, council: ArcGisCouncil) -> None:
        self.council = council
        self.council_id = council.council_id
        self.name = council.name
        self.unique_id_prefix = council.unique_id_prefix
        self.default_sensor_name = council.default_sensor_name
        # No ArcGIS council currently publishes a kerbside schedule as a
        # feature service, so kerbside is not supported for these councils.
        self.supports_kerbside = False

    # ── Config flow ──────────────────────────────────────────────────────

    def fetch_suburbs(self) -> list[str]:
        c = self.council
        rows = self._distinct(c.suburb_field, f"{c.suburb_field} IS NOT NULL", context="Suburb list")
        return sorted({r[c.suburb_field] for r in rows if r.get(c.suburb_field)})

    def fetch_streets(self, suburb: str) -> list[str]:
        c = self.council
        rows = self._distinct(
            c.street_field,
            f"{c.suburb_field} = '{escape(suburb)}' AND {c.street_field} IS NOT NULL",
            context="Street list",
        )
        return sorted({r[c.street_field] for r in rows if r.get(c.street_field)})

    def fetch_house_numbers(self, suburb: str, street: str) -> dict[str, str]:
        c = self.council
        fields = ",".join((c.house_field, *c.key_fields))
        rows = self._distinct(
            fields,
            f"{c.suburb_field} = '{escape(suburb)}' AND {c.street_field} = '{escape(street)}'",
            context="House number list",
            order_by=c.house_field,
        )
        # Units share a house number and have the same collections, so the
        # first key found for each house number is used.
        houses: dict[str, str] = {}
        for row in rows:
            house = str(row.get(c.house_field) or "").strip()
            if not house or house == "0":
                continue
            if any(row.get(f) in (None, "") for f in c.key_fields):
                continue
            houses.setdefault(house, self._key_from_row(row))
        return dict(sorted(houses.items(), key=lambda item: house_sort_key(item[0])))

    # ── Sensor updates ───────────────────────────────────────────────────

    def fetch_property(self, key: str) -> PropertyRecord:
        c = self.council
        values = key.split("/", len(c.key_fields) - 1)
        if len(values) != len(c.key_fields):
            raise ValueError(f"Invalid property key for {c.name}: {key}")
        where = " AND ".join(f"{f} = '{escape(v)}'" for f, v in zip(c.key_fields, values))
        rows = self._query(
            {
                "where": self._where(where),
                "outFields": "*",
                "returnGeometry": "false",
                "resultRecordCount": "1",
            },
            context="Collection day",
        )
        if not rows:
            raise ValueError(
                f"{c.name} returned no results for property {key}. "
                "Please check that the property is correct."
            )
        row = rows[0]

        day_text = str(row.get(c.day_field) or "").strip()
        weekday = WEEKDAYS.get(day_text[:3].upper())
        if weekday is None:
            raise ValueError(f"Unrecognised collection day '{day_text}' for property {key}")

        week = str(row.get(c.week_field) or "").strip().upper()
        if week == "WEEK 1":
            anchor = c.week1_anchor
        elif week == "WEEK 2":
            anchor = c.week1_anchor + timedelta(days=7)
        else:
            raise ValueError(f"Unrecognised recycling week '{week}' for property {key}")

        return PropertyRecord(
            key=key,
            suburb=row.get(c.suburb_field) or "",
            street=row.get(c.street_field) or "",
            house_number=str(row.get(c.house_field) or ""),
            collection_day=day_text,
            weekday=weekday,
            recycle_anchor=anchor,
        )

    # ── Helpers ──────────────────────────────────────────────────────────

    def _key_from_row(self, row: dict) -> str:
        return "/".join(str(row[f]).strip() for f in self.council.key_fields)

    def _where(self, where: str) -> str:
        extra = self.council.extra_where
        return f"({where}) AND ({extra})" if extra else where

    def _distinct(self, fields: str, where: str, *, context: str, order_by: str | None = None) -> list[dict]:
        # returnDistinctValues never returns geometry, which some layers send
        # even when asked not to.
        return self._query(
            {
                "where": self._where(where),
                "outFields": fields,
                "returnDistinctValues": "true",
                "returnGeometry": "false",
                "orderByFields": order_by or fields,
            },
            context=context,
        )

    def _query(self, params: dict, *, context: str, url: str | None = None) -> list[dict]:
        query_url = f"{url or self.council.url}/query"
        params = {**params, "f": "json"}
        _LOGGER.debug("%s request: %s %s", context, query_url, params)
        try:
            response = requests.get(query_url, params=params, timeout=TIMEOUT)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as err:
            _LOGGER.error("%s API request failed: %s", context, err)
            raise
        except ValueError as err:
            _LOGGER.error("%s API returned invalid JSON: %s", context, err)
            raise

        if "error" in payload:
            error = payload["error"]
            raise ValueError(f"{context} API error {error.get('code')}: {error.get('message')}")
        if payload.get("exceededTransferLimit"):
            _LOGGER.warning("%s: more results than the council's API returns in one request", context)
        return [feature.get("attributes", {}) for feature in payload.get("features", [])]

