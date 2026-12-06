"""Brisbane City Council provider.

Data: Brisbane Open Data "Waste and recycling — Bin Collection Calendar"
(dataset ``bin-collection-calendar``, Opendatasoft Explore API v2.1, CC BY 4.0).
One record per residential property with its collection day, the next red,
yellow and green bin dates and the suburb's kerbside large item dates.
"""
from __future__ import annotations

import logging
from time import strptime
from urllib.parse import quote_plus

import requests
from dateutil.parser import parse

from .base import KerbsideRecord, PropertyRecord, WasteProvider

_LOGGER = logging.getLogger(__name__)

BASE_URL = (
    "https://data.brisbane.qld.gov.au/api/explore/v2.1/catalog/datasets"
    "/{dataset_id}/records?where={query}&limit={limit}"
)

CALENDAR_DATASET = "bin-collection-calendar"

UPDATE_LIMIT = 1
CONFIG_LIMIT = 1000
TIMEOUT = 10


class BrisbaneProvider(WasteProvider):
    """Brisbane City Council."""

    council_id = "brisbane"
    name = "Brisbane City Council"
    unique_id_prefix = ""            # Keeps existing unique ids unchanged
    supports_kerbside = True
    default_sensor_name = "Brisbane Bin Day"

    # ── Config flow ──────────────────────────────────────────────────────

    def fetch_suburbs(self) -> list[str]:
        url = self._url("suburb IS NOT NULL", CONFIG_LIMIT)
        url += "&select=suburb&group_by=suburb&order_by=suburb"
        rows = self._get(url, context="Suburb list")
        return [r["suburb"] for r in rows if r.get("suburb")]

    def fetch_streets(self, suburb: str) -> list[str]:
        url = self._url(f'suburb="{suburb}"', CONFIG_LIMIT)
        url += "&select=street_name&group_by=street_name&order_by=street_name"
        rows = self._get(url, context="Street list")
        return [r["street_name"] for r in rows if r.get("street_name")]

    def fetch_house_numbers(self, suburb: str, street: str) -> dict[str, str]:
        url = self._url(f'suburb="{suburb}" AND street_name="{street}"', CONFIG_LIMIT)
        url += (
            "&select=house_number,property_id"
            "&group_by=house_number,property_id&order_by=house_number"
        )
        rows = self._get(url, context="House number list")
        # Units share a house number and have the same collections, so any
        # property_id for the house number will do.
        return {
            str(r["house_number"]): str(r["property_id"])
            for r in rows
            if r.get("house_number") and r.get("property_id")
        }

    # ── Sensor updates ───────────────────────────────────────────────────

    def fetch_property(self, key: str) -> PropertyRecord:
        url = self._url(quote_plus(f'property_id = "{key}"'), UPDATE_LIMIT)
        rows = self._get(url, context="Bin collection calendar")
        if not rows:
            raise ValueError(
                f"Bin collection calendar returned no results for property {key}. "
                "Please check that the property number is correct."
            )
        row = rows[0]

        if not row.get("next_yellow_bin"):
            raise ValueError(f"No recycling date published for property {key}")

        kerbside = None
        if row.get("date_of_collection") and row.get("items_out_on_footpath"):
            kerbside = KerbsideRecord(
                collection_date=parse(row["date_of_collection"]).isoformat(),
                on_footpath_date=parse(row["items_out_on_footpath"]).isoformat(),
            )

        return PropertyRecord(
            key=key,
            suburb=row["suburb"],
            street=row["street_name"],
            house_number=row["house_number"],
            collection_day=row["collection_day"],
            weekday=strptime(row["collection_day"], "%A").tm_wday,
            # The published "next" yellow date is used only as an anchor for
            # the fortnight, so it stays correct between dataset refreshes.
            recycle_anchor=parse(row["next_yellow_bin"]).date(),
            zone=None,  # Not published in this dataset
            kerbside=kerbside,
        )

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _url(query: str, limit: int) -> str:
        return BASE_URL.format(dataset_id=CALENDAR_DATASET, query=query, limit=limit)

    @staticmethod
    def _get(url: str, *, context: str) -> list[dict]:
        _LOGGER.debug("%s request: %s", context, url)
        try:
            response = requests.get(url, timeout=TIMEOUT)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException as err:
            _LOGGER.error("%s API request failed: %s", context, err)
            raise
        except ValueError as err:
            _LOGGER.error("%s API returned invalid JSON: %s", context, err)
            raise

        results = payload.get("results", [])
        if results:
            first = results[0]
            if isinstance(first, dict) and "error_code" in first:
                raise ValueError(
                    f"{context} API error {first.get('error_code')}: "
                    f"{first.get('error_message')}"
                )
        return results
