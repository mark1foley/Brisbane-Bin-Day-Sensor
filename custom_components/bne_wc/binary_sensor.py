import math
import requests
import logging

from dateutil.parser import parse
from datetime import datetime, timedelta

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import Throttle
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    ATTR_PROPERTY_NUMBER, ATTR_SUBURB, ATTR_STREET, ATTR_HOUSE_NUMBER,
    ATTR_COLLECTION_DAY, ATTR_COLLECTION_ZONE, ATTR_NEXT_COLLECTION_DATE,
    ATTR_NEXT_KERBSIDE_COLLECTION_DATE, ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE,
    ATTR_KERBSIDE_DUE_IN, ATTR_KERBSIDE_ALERT_HOURS, ATTR_DUE_IN,
    ATTR_ALERT_HOURS, ATTR_EXTRA_BIN, ATTR_RECYCLE_WEEK, ATTR_LAST_UPDATE_FAILED,
    CONF_COUNCIL, CONF_PROPERTY_NUMBER, CONF_ICON, CONF_RECYCLE_ICON,
    CONF_KERBSIDE_ICON, CONF_ALERT_HOURS, CONF_KERBSIDE_ALERT_HOURS,
    CONF_HAS_GREEN_BIN, CONF_COLLECTION_TIME, CONF_SENSOR_NAME,
    DEFAULT_COUNCIL, DEFAULT_SENSOR_NAME,
    DEFAULT_ICON, DEFAULT_RECYCLE_ICON, DEFAULT_KERBSIDE_ICON,
    DEFAULT_ALERT_HOURS, DEFAULT_KERBSIDE_ALERT_HOURS,
    HOUR_SECONDS, CONF_ENABLE_KERBSIDE, CONF_ENABLE_BIN_SENSORS,
)
from .providers import PropertyRecord, WasteProvider, get_provider

_LOGGER = logging.getLogger(__name__)

MIN_TIME_BETWEEN_UPDATES = timedelta(seconds=300)

WEEK_DAYS = 7
DAY_HOURS = 24


def due_in_hours(time_stamp: datetime, *, label: str | None = None):
    """Get the remaining hours from now until a given datetime object."""
    diff = time_stamp - dt_util.now()
    total_seconds = diff.total_seconds()
    if total_seconds < 0:
        return 0
    hours = math.ceil(total_seconds / HOUR_SECONDS)
    _LOGGER.debug(
        "...%s Due In: Now: %s Next Collection: %s Seconds: %s, Hours: %s",
        label, dt_util.now(), time_stamp, total_seconds, hours,
    )
    return hours


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Brisbane Waste Collection sensors from a config entry."""
    config = {**entry.data, **entry.options}

    provider = get_provider(config.get(CONF_COUNCIL, DEFAULT_COUNCIL))
    enable_kerbside = bool(config.get(CONF_ENABLE_KERBSIDE)) and provider.supports_kerbside

    shared_data = BneWasteCollectionData(
        provider=provider,
        property_number=config[CONF_PROPERTY_NUMBER],
        has_green_bin=config.get(CONF_HAS_GREEN_BIN, False),
        collection_time=config.get(CONF_COLLECTION_TIME, "05:00"),
        enable_kerbside=enable_kerbside,
    )

    # Bin sensors default to on (older entries don't have the option). They
    # can only be switched off when the kerbside sensor is on.
    enable_bins = bool(config.get(CONF_ENABLE_BIN_SENSORS, True)) or not enable_kerbside

    name = config.get(CONF_SENSOR_NAME, DEFAULT_SENSOR_NAME)
    sensors = []

    if enable_bins:
        sensors += [
            BneWasteCollectionSensor(
                shared_data=shared_data,
                name=name,
                icon=config.get(CONF_ICON, DEFAULT_ICON),
                alert_hours=config.get(CONF_ALERT_HOURS, DEFAULT_ALERT_HOURS),
                recycle_week=False,
            ),
            BneWasteCollectionSensor(
                shared_data=shared_data,
                name=f"{name} (Recycle)",
                icon=config.get(CONF_RECYCLE_ICON, DEFAULT_RECYCLE_ICON),
                alert_hours=config.get(CONF_ALERT_HOURS, DEFAULT_ALERT_HOURS),
                recycle_week=True,
            ),
        ]

    if enable_kerbside:
        sensors.append(
            BneWasteCollectionKerbsideSensor(
                shared_data,
                f"{name} (Kerbside)",
                config.get(CONF_KERBSIDE_ICON, DEFAULT_KERBSIDE_ICON),
                config.get(CONF_KERBSIDE_ALERT_HOURS, DEFAULT_KERBSIDE_ALERT_HOURS),
            )
        )

    _remove_disabled_entities(hass, shared_data, {s._attr_unique_id for s in sensors})
    async_add_entities(sensors)


def _remove_disabled_entities(hass: HomeAssistant, shared_data, created: set[str]) -> None:
    """Remove entities for sensors that have been switched off in the options,
    so they don't linger in the entity registry as unavailable."""
    registry = er.async_get(hass)
    base = shared_data.unique_id_base
    for suffix in ("general", "recycle", "kerbside"):
        unique_id = f"bne_wc_{base}_{suffix}"
        if unique_id in created:
            continue
        entity_id = registry.async_get_entity_id("binary_sensor", DOMAIN, unique_id)
        if entity_id:
            _LOGGER.info("Removing %s: sensor switched off in options", entity_id)
            registry.async_remove(entity_id)


class BneWasteCollectionSensor(BinarySensorEntity):
    def __init__(self, shared_data, name, icon, alert_hours, recycle_week):
        self.data = shared_data
        self._name = name
        self._icon = icon
        self._alert_hours = alert_hours
        self._recycle_week = recycle_week
        self._attrs = {}
        self._attr_unique_id = f"bne_wc_{shared_data.unique_id_base}_{'recycle' if recycle_week else 'general'}"
        
    @property
    def name(self):
        return self._name

    @property
    def icon(self):
        return self._icon

    @property
    def is_on(self) -> bool:
        due = self._attrs.get(ATTR_DUE_IN, -1)
        return 0 < due <= self._alert_hours

    @property
    def extra_state_attributes(self):
        return {
            ATTR_ALERT_HOURS: self._alert_hours,
            ATTR_PROPERTY_NUMBER: self._attrs.get(ATTR_PROPERTY_NUMBER),
            ATTR_SUBURB: self._attrs.get(ATTR_SUBURB),
            ATTR_STREET: self._attrs.get(ATTR_STREET),
            ATTR_HOUSE_NUMBER: self._attrs.get(ATTR_HOUSE_NUMBER),
            ATTR_COLLECTION_DAY: self._attrs.get(ATTR_COLLECTION_DAY),
            ATTR_COLLECTION_ZONE: self._attrs.get(ATTR_COLLECTION_ZONE),
            ATTR_NEXT_COLLECTION_DATE: self._attrs.get(ATTR_NEXT_COLLECTION_DATE),
            ATTR_EXTRA_BIN: self._attrs.get(ATTR_EXTRA_BIN),
            ATTR_DUE_IN: self._attrs.get(ATTR_DUE_IN),
            ATTR_RECYCLE_WEEK: self._attrs.get(ATTR_RECYCLE_WEEK),
            ATTR_LAST_UPDATE_FAILED: self.data.last_update_failed,
        }

    def update(self):
        self.data.update()
        base = dict(self.data.data)

        if ATTR_NEXT_COLLECTION_DATE not in base:
            _LOGGER.warning(
                "%s: skipping update, no data available (API may have failed)",
                self._name,
            )
            return

        next_is_recycle = base.pop("_next_is_recycle_week", False)
        base[ATTR_RECYCLE_WEEK] = self._recycle_week

        if self._recycle_week:
            base[ATTR_EXTRA_BIN] = "Yellow/Recycling"
            if not next_is_recycle:
                base[ATTR_NEXT_COLLECTION_DATE] = (
                    parse(base[ATTR_NEXT_COLLECTION_DATE]) + timedelta(days=7)
                ).isoformat()
        else:
            if next_is_recycle:
                base[ATTR_NEXT_COLLECTION_DATE] = (
                    parse(base[ATTR_NEXT_COLLECTION_DATE]) + timedelta(days=7)
                ).isoformat()
            base[ATTR_EXTRA_BIN] = (
                "Green/Garden" if self.data._has_green_bin else ""
            )

        base[ATTR_DUE_IN] = due_in_hours(
            dt_util.as_local(parse(base[ATTR_NEXT_COLLECTION_DATE])),
            label=self._name,
        )
        self._attrs = base


class BneWasteCollectionKerbsideSensor(BinarySensorEntity):
    def __init__(self, shared_data, name, icon, alert_hours):
        self.data = shared_data
        self._name = name
        self._icon = icon
        self._alert_hours = alert_hours
        self._attrs = {}
        self._attr_unique_id = f"bne_wc_{shared_data.unique_id_base}_kerbside"

    @property
    def name(self):
        return self._name

    @property
    def icon(self):
        return self._icon

    @property
    def is_on(self) -> bool:
        due = self._attrs.get(ATTR_KERBSIDE_DUE_IN, -1)
        return 0 < due <= self._alert_hours

    @property
    def extra_state_attributes(self):
        return {**self._attrs, ATTR_LAST_UPDATE_FAILED: self.data.last_update_failed}

    def update(self):
        self.data.update()
        base = dict(self.data.data)

        if (
            ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE not in base
            or ATTR_NEXT_KERBSIDE_COLLECTION_DATE not in base
        ):
            _LOGGER.warning("Kerbside data unavailable (missing suburb or no API results)")
            self._attrs = {}
            return

        self._attrs = {
            ATTR_NEXT_KERBSIDE_COLLECTION_DATE: parse(base[ATTR_NEXT_KERBSIDE_COLLECTION_DATE]),
            ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE: parse(base[ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE]),
            ATTR_KERBSIDE_DUE_IN: due_in_hours(
                dt_util.as_local(parse(base[ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE])),
                label=self._name,
            ),
            ATTR_KERBSIDE_ALERT_HOURS: self._alert_hours,
        }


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

        # (fetched_at, value) tuples
        self._property_cache: tuple[datetime, PropertyRecord] | None = None
        self._kerbside_cache: tuple[datetime, dict] | None = None
        self.last_update_failed = False

    @property
    def unique_id_base(self) -> str:
        """Property part of entity unique ids (unchanged for Brisbane)."""
        return f"{self._provider.unique_id_prefix}{self._property_number}"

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
