"""Collection calendar for a waste collection service.

The calendar stores nothing. Its events are calculated from the same schedule
the binary sensors use (collection day, recycle week, green bin setting and,
where the council publishes it, the next kerbside collection), so it can't get
out of date and makes no API calls of its own.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from dateutil.parser import parse

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import (
    ATTR_NEXT_KERBSIDE_COLLECTION_DATE,
    ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE,
    CONF_ENABLE_CALENDAR,
    CONF_SENSOR_NAME,
    DEFAULT_CALENDAR_ICON,
    DEFAULT_SENSOR_NAME,
    DOMAIN,
)
from .data import BneWasteCollectionData
from .providers.base import week_monday

_LOGGER = logging.getLogger(__name__)

#: Collection events last an hour from the collection time.
EVENT_DURATION = timedelta(hours=1)
#: How far ahead to look for the next event (more than a fortnight).
NEXT_EVENT_WINDOW = timedelta(days=15)

TITLE_RECYCLE = "🔴🟡 Red & Yellow bins"
TITLE_GREEN = "🔴🟢 Red & Green bins"
TITLE_GENERAL = "🔴 Red bin"
TITLE_KERBSIDE_OUT = "Kerbside: put items out"
TITLE_KERBSIDE = "Kerbside collection"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the collection calendar if it is switched on."""
    config = {**entry.data, **entry.options}
    shared_data: BneWasteCollectionData = hass.data[DOMAIN][entry.entry_id]
    unique_id = f"bne_wc_{shared_data.unique_id_base}_calendar"

    if not config.get(CONF_ENABLE_CALENDAR, False):
        # Remove the calendar if it was switched off, so it doesn't linger
        # in the entity registry as unavailable.
        registry = er.async_get(hass)
        entity_id = registry.async_get_entity_id("calendar", DOMAIN, unique_id)
        if entity_id:
            _LOGGER.info("Removing %s: calendar switched off in options", entity_id)
            registry.async_remove(entity_id)
        return

    async_add_entities(
        [
            BinDayCalendar(
                shared_data,
                config.get(CONF_SENSOR_NAME, DEFAULT_SENSOR_NAME),
                unique_id,
            )
        ],
        update_before_add=True,
    )


def collection_events(
    data: BneWasteCollectionData, start: datetime, end: datetime
) -> list[CalendarEvent]:
    """Return the collection events overlapping ``start`` to ``end``."""
    record = data.record
    if record is None:
        return []

    events: list[CalendarEvent] = []
    tz_start = dt_util.as_local(start)
    tz_end = dt_util.as_local(end)

    # First collection day on or before the start of the range (an event
    # that started just before the range may still overlap it).
    day = tz_start.date() - timedelta(days=1)
    day -= timedelta(days=(day.weekday() - record.weekday) % 7)

    while True:
        event_start = dt_util.as_local(datetime.combine(day, data.collection_time))
        if event_start >= tz_end:
            break
        event_end = event_start + EVENT_DURATION
        if event_end > tz_start:
            events.append(_bin_event(data, day, event_start, event_end))
        day += timedelta(days=7)

    events += _kerbside_events(data, tz_start, tz_end)
    events.sort(key=_sort_key)
    return events


def _bin_event(
    data: BneWasteCollectionData, day: date, start: datetime, end: datetime
) -> CalendarEvent:
    """Build the event for one weekly collection."""
    if data.provider.is_recycle_week(data.record, week_monday(day)):
        summary, description = TITLE_RECYCLE, "General waste and recycling"
    elif data.has_green_bin:
        summary, description = TITLE_GREEN, "General waste and garden organics"
    else:
        summary, description = TITLE_GENERAL, "General waste"
    return CalendarEvent(
        start=start,
        end=end,
        summary=summary,
        description=description,
        uid=f"{data.unique_id_base}-{day.isoformat()}-bins",
    )


def _kerbside_events(
    data: BneWasteCollectionData, start: datetime, end: datetime
) -> list[CalendarEvent]:
    """All-day events for the next kerbside collection, if known."""
    events = []
    for key, summary, suffix in (
        (ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE, TITLE_KERBSIDE_OUT, "kerbside-out"),
        (ATTR_NEXT_KERBSIDE_COLLECTION_DATE, TITLE_KERBSIDE, "kerbside"),
    ):
        value = data.data.get(key)
        if not value:
            continue
        try:
            day = parse(str(value)).date()
        except (ValueError, OverflowError):
            continue
        # All-day events end at the start of the following day
        event = CalendarEvent(
            start=day,
            end=day + timedelta(days=1),
            summary=summary,
            uid=f"{data.unique_id_base}-{day.isoformat()}-{suffix}",
        )
        if _sort_key(event) < end and _end_of(event) > start:
            events.append(event)
    return events


def _sort_key(event: CalendarEvent) -> datetime:
    start = event.start
    if isinstance(start, datetime):
        return start
    return dt_util.as_local(datetime.combine(start, datetime.min.time()))


class BinDayCalendar(CalendarEntity):
    """Read-only calendar of upcoming collections for one service."""

    _attr_icon = DEFAULT_CALENDAR_ICON

    def __init__(self, shared_data: BneWasteCollectionData, name: str, unique_id: str) -> None:
        self.data = shared_data
        self._attr_name = name
        self._attr_unique_id = unique_id

    @property
    def event(self) -> CalendarEvent | None:
        """The current or next event."""
        now = dt_util.now()
        for event in collection_events(self.data, now, now + NEXT_EVENT_WINDOW):
            if _end_of(event) > now:
                return event
        return None

    def update(self) -> None:
        """Refresh the shared data (throttled; shared with the sensors)."""
        self.data.update()

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Events between two dates, for the Calendar panel and cards."""
        return collection_events(self.data, start_date, end_date)


def _end_of(event: CalendarEvent) -> datetime:
    end = event.end
    if isinstance(end, datetime):
        return end
    return dt_util.as_local(datetime.combine(end, datetime.min.time()))
