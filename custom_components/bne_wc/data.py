"""Shared council data for one waste collection service.

One instance is created per config entry in ``__init__.py`` and shared by the
binary sensors and the calendar, so a service makes one set of API calls
whichever entities are enabled.
"""
from __future__ import annotations

import logging
from datetime import datetime, time, timedelta

import requests
from dateutil.parser import parse

from homeassistant.util import Throttle
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_COLLECTION_DAY, ATTR_COLLECTION_ZONE, ATTR_HOUSE_NUMBER,
    ATTR_NEXT_COLLECTION_DATE, ATTR_NEXT_KERBSIDE_COLLECTION_DATE,
    ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE, ATTR_PROPERTY_NUMBER, ATTR_STREET,
    ATTR_SUBURB, CONF_COLLECTION_TIME, CONF_COUNCIL, CONF_ENABLE_CALENDAR,
    CONF_ENABLE_KERBSIDE, CONF_HAS_GREEN_BIN, CONF_PROPERTY_NUMBER,
    DEFAULT_COLLECTION_TIME, DEFAULT_COUNCIL,
)
from .providers import PropertyRecord, WasteProvider, get_provider

_LOGGER = logging.getLogger(__name__)

MIN_TIME_BETWEEN_UPDATES = timedelta(seconds=300)


def create_collection_data(config: dict) -> "BneWasteCollectionData":
    """Create the shared data object for a service from its merged
    config entry data and options."""
    provider = get_provider(config.get(CONF_COUNCIL, DEFAULT_COUNCIL))
    # Kerbside dates are fetched when the kerbside sensor or the calendar
    # needs them, and only if the council publishes them.
    fetch_kerbside = provider.supports_kerbside and (
        bool(config.get(CONF_ENABLE_KERBSIDE)) or bool(config.get(CONF_ENABLE_CALENDAR))
    )
    return BneWasteCollectionData(
        provider=provider,
        property_number=config[CONF_PROPERTY_NUMBER],
        has_green_bin=config.get(CONF_HAS_GREEN_BIN, False),
        collection_time=config.get(CONF_COLLECTION_TIME, DEFAULT_COLLECTION_TIME),
        enable_kerbside=fetch_kerbside,
    )


class BneWasteCollectionData:
    """Fetches and caches council waste + kerbside data for one property.

    All council-specific work is delegated to the provider; this class only
    caches results and works out the next collection date.
    """

    def __init__(
        self,
        provider: WasteProvider,
        property_number,
        has_green_bin,
        collection_time,
        enable_kerbside,
    ):
        self._provider = provider
        self._property_number = str(property_number)
        self._has_green_bin = has_green_bin
        self._collection_time = datetime.strptime(collection_time, "%H:%M").time()
        self._enable_kerbside = enable_kerbside
        self.data = {}
        #: Property record from the last successful update (used by the calendar)
        self.record: PropertyRecord | None = None

        # (fetched_at, value) tuples
        self._property_cache: tuple[datetime, PropertyRecord] | None = None
        self._kerbside_cache: tuple[datetime, dict] | None = None
        self.last_update_failed = False

    @property
    def unique_id_base(self) -> str:
        """Property part of entity unique ids (unchanged for Brisbane)."""
        return f"{self._provider.unique_id_prefix}{self._property_number}"

    @property
    def provider(self) -> WasteProvider:
        return self._provider

    @property
    def has_green_bin(self) -> bool:
        return bool(self._has_green_bin)

    @property
    def collection_time(self) -> time:
        return self._collection_time

    @Throttle(MIN_TIME_BETWEEN_UPDATES)
    def update(self):
        try:
            record = self._get_property()
            data = self._collection_day_data(record)
            week_start = (
                parse(data[ATTR_NEXT_COLLECTION_DATE]).date()
                - timedelta(days=record.weekday)
            )
            data["_next_is_recycle_week"] = self._provider.is_recycle_week(record, week_start)

            if self._enable_kerbside:
                data.update(self._get_kerbside(record))

            self.data = data
            self.record = record
            self.last_update_failed = False
        except (requests.RequestException, ValueError) as err:
            _LOGGER.error(
                "BneWasteCollection update failed, will retry next cycle: %s", err
            )
            self.last_update_failed = True

    def _is_cache_valid(self, cached_dt):
        return cached_dt and (dt_util.now() - cached_dt) < timedelta(hours=1)

    def _get_property(self) -> PropertyRecord:
        if self._property_cache and self._is_cache_valid(self._property_cache[0]):
            _LOGGER.debug("Using cached collection day data")
            return self._property_cache[1]
        record = self._provider.fetch_property(self._property_number)
        self._property_cache = (dt_util.now(), record)
        return record

    def _collection_day_data(self, record: PropertyRecord) -> dict:
        """Work out the next collection date. Recalculated on every update,
        so a cached record never yields a date in the past."""
        now_local = dt_util.as_local(dt_util.now())
        days_ahead = record.weekday - now_local.weekday()
        if days_ahead < 0:
            days_ahead += 7
        elif days_ahead == 0 and now_local.time() >= self._collection_time:
            days_ahead = 7

        next_date = dt_util.as_local(
            datetime.combine(
                now_local.date() + timedelta(days=days_ahead),
                self._collection_time,
            )
        )

        return {
            ATTR_PROPERTY_NUMBER: self._property_number,
            ATTR_SUBURB: record.suburb,
            ATTR_STREET: record.street,
            ATTR_HOUSE_NUMBER: record.house_number,
            ATTR_COLLECTION_DAY: record.collection_day,
            ATTR_COLLECTION_ZONE: record.zone,
            ATTR_NEXT_COLLECTION_DATE: next_date.isoformat(),
        }

    def _get_kerbside(self, record: PropertyRecord) -> dict:
        if self._kerbside_cache and self._is_cache_valid(self._kerbside_cache[0]):
            _LOGGER.debug("Using cached kerbside data")
            return dict(self._kerbside_cache[1])
        kerbside = self._provider.fetch_kerbside(record)
        data = (
            {
                ATTR_NEXT_KERBSIDE_COLLECTION_DATE: kerbside.collection_date,
                ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE: kerbside.on_footpath_date,
            }
            if kerbside
            else {}
        )
        if kerbside:
            self._kerbside_cache = (dt_util.now(), data)
        return dict(data)
