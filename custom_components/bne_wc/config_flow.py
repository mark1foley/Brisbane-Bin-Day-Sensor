"""Config flow for Brisbane Bin Day Sensor."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_ALERT_HOURS,
    CONF_COLLECTION_TIME,
    CONF_COUNCIL,
    CONF_ENABLE_BIN_SENSORS,
    CONF_ENABLE_CALENDAR,
    CONF_ENABLE_KERBSIDE,
    CONF_HAS_GREEN_BIN,
    CONF_SENSOR_NAME,
    CONF_SUBURB,
    CONF_STREET_NAME,
    CONF_HOUSE_NUMBER,
    CONF_ICON,
    CONF_KERBSIDE_ALERT_HOURS,
    CONF_KERBSIDE_ICON,
    CONF_PROPERTY_NUMBER,
    CONF_RECYCLE_ICON,
    DEFAULT_SENSOR_NAME,
    DEFAULT_ICON,
    DEFAULT_RECYCLE_ICON,
    DEFAULT_KERBSIDE_ICON,
    DEFAULT_ALERT_HOURS,
    DEFAULT_KERBSIDE_ALERT_HOURS,
    DEFAULT_COLLECTION_TIME,
    DEFAULT_COUNCIL,
    DOMAIN,
)
from .providers import PROVIDERS, get_provider
from .providers.base import house_sort_key

_LOGGER = logging.getLogger(__name__)

def _options_schema(defaults: dict, supports_kerbside: bool = True) -> vol.Schema:
    """Build the shared schema used by the property step, reconfigure and options.

    Kerbside options are only shown if the council publishes kerbside data.
    The calendar is available for every council and is off by default.
    """
    schema = {
        vol.Optional(CONF_ICON, default=defaults.get(CONF_ICON, DEFAULT_ICON)): selector.IconSelector(),
        vol.Optional(CONF_RECYCLE_ICON, default=defaults.get(CONF_RECYCLE_ICON, DEFAULT_RECYCLE_ICON)): selector.IconSelector(),
        vol.Optional(CONF_ALERT_HOURS, default=defaults.get(CONF_ALERT_HOURS, DEFAULT_ALERT_HOURS)): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=168, step=1, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Optional(CONF_COLLECTION_TIME, default=defaults.get(CONF_COLLECTION_TIME, DEFAULT_COLLECTION_TIME)): selector.TimeSelector(),
        vol.Optional(CONF_HAS_GREEN_BIN, default=defaults.get(CONF_HAS_GREEN_BIN, False)): selector.BooleanSelector(),
    }
    schema[vol.Optional(CONF_ENABLE_BIN_SENSORS, default=defaults.get(CONF_ENABLE_BIN_SENSORS, True))] = selector.BooleanSelector()
    if supports_kerbside:
        schema.update({
            vol.Optional(CONF_ENABLE_KERBSIDE, default=defaults.get(CONF_ENABLE_KERBSIDE, False)): selector.BooleanSelector(),
            vol.Optional(CONF_KERBSIDE_ICON, default=defaults.get(CONF_KERBSIDE_ICON, DEFAULT_KERBSIDE_ICON)): selector.IconSelector(),
            vol.Optional(CONF_KERBSIDE_ALERT_HOURS, default=defaults.get(CONF_KERBSIDE_ALERT_HOURS, DEFAULT_KERBSIDE_ALERT_HOURS)): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=168, step=1, mode=selector.NumberSelectorMode.BOX)
            ),
        })
    schema[vol.Optional(CONF_ENABLE_CALENDAR, default=defaults.get(CONF_ENABLE_CALENDAR, False))] = selector.BooleanSelector()
    return vol.Schema(schema)


def _no_sensors_selected(user_input: dict, defaults: dict, supports_kerbside: bool = True) -> bool:
    """True if the bin sensors, kerbside sensor and calendar are all switched off."""
    values = {**defaults, **user_input}
    return not (
        values.get(CONF_ENABLE_BIN_SENSORS, True)
        or (supports_kerbside and values.get(CONF_ENABLE_KERBSIDE, False))
        or values.get(CONF_ENABLE_CALENDAR, False)
    )


def _entry_provider(entry: config_entries.ConfigEntry):
    """Return the provider for an existing config entry."""
    return get_provider(entry.data.get(CONF_COUNCIL, DEFAULT_COUNCIL))


def _strip_seconds(time_str: str) -> str:
    """Ensure time value is stored as HH:MM, stripping seconds if present."""
    return time_str[:5] if len(time_str) > 5 else time_str

class BneWasteConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Brisbane Bin Day Sensor."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialise flow state shared across steps."""
        self._suburbs: list[str] = []
        self._streets: list[str] = []
        self._house_numbers: dict[str, str] = {}
        self._selected_suburb: str = ""
        self._selected_street: str = ""
        self._config_entry: config_entries.ConfigEntry | None = None  # Initialize _config_entry
        self._council: str = DEFAULT_COUNCIL
        self._provider = get_provider(self._council)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 1 – select council."""
        if user_input is not None:
            self._council = user_input[CONF_COUNCIL]
            self._provider = get_provider(self._council)
            self._suburbs = []
            return await self.async_step_suburb()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_COUNCIL, default=DEFAULT_COUNCIL): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(value=cid, label=cls.name)
                                for cid, cls in PROVIDERS.items()
                            ],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    async def async_step_suburb(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 2 – select suburb."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._selected_suburb = user_input[CONF_SUBURB]
            try:
                self._streets = await self.hass.async_add_executor_job(self._provider.fetch_streets, self._selected_suburb)
            except Exception:
                _LOGGER.exception("Failed to fetch streets for %s", self._selected_suburb)
                errors["base"] = "cannot_connect"
            else:
                if self._streets:
                    return await self.async_step_street()
                errors["base"] = "no_streets_found"

        if not self._suburbs:
            try:
                self._suburbs = await self.hass.async_add_executor_job(self._provider.fetch_suburbs)
            except Exception:
                _LOGGER.exception("Failed to fetch suburbs")
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="suburb",
            data_schema=vol.Schema(
                {vol.Required(CONF_SUBURB): vol.In(self._suburbs)}
            ),
            errors=errors,
            description_placeholders={"council": self._provider.name},
        )

    async def async_step_street(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 3 – select street."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._selected_street = user_input[CONF_STREET_NAME]
            try:
                self._house_numbers = await self.hass.async_add_executor_job(
                    self._provider.fetch_house_numbers, self._selected_suburb, self._selected_street
                )
            except Exception:
                _LOGGER.exception("Failed to fetch properties for %s / %s", self._selected_suburb, self._selected_street)
                errors["base"] = "cannot_connect"
            else:
                if self._house_numbers:
                    return await self.async_step_property()
                errors["base"] = "no_properties_found"

        return self.async_show_form(
            step_id="street",
            data_schema=vol.Schema(
                {vol.Required(CONF_STREET_NAME): vol.In(self._streets)}
            ),
            errors=errors,
            description_placeholders={"suburb": self._selected_suburb},
        )

    async def async_step_property(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 4 – select house number and configure all sensor options."""
        errors: dict[str, str] = {}

        house_map = self._house_numbers

        if user_input is not None:
            selected_house = user_input[CONF_HOUSE_NUMBER]
            property_number = house_map.get(selected_house)
            if not property_number:
                errors["base"] = "property_not_found"
            elif _no_sensors_selected(user_input, {}, self._provider.supports_kerbside):
                errors["base"] = "no_sensors_selected"
            else:
                entry_data = {
                    CONF_COUNCIL: self._council,
                    CONF_SENSOR_NAME: user_input.get(CONF_SENSOR_NAME, self._provider.default_sensor_name),
                    CONF_PROPERTY_NUMBER: property_number,
                    CONF_ENABLE_KERBSIDE: user_input.get(CONF_ENABLE_KERBSIDE, False),
                    CONF_ENABLE_BIN_SENSORS: user_input.get(CONF_ENABLE_BIN_SENSORS, True),
                    CONF_ENABLE_CALENDAR: user_input.get(CONF_ENABLE_CALENDAR, False),
                    CONF_ICON: user_input.get(CONF_ICON, DEFAULT_ICON),
                    CONF_RECYCLE_ICON: user_input.get(CONF_RECYCLE_ICON, DEFAULT_RECYCLE_ICON),
                    CONF_ALERT_HOURS: user_input.get(CONF_ALERT_HOURS, DEFAULT_ALERT_HOURS),
                    CONF_COLLECTION_TIME: _strip_seconds(user_input.get(CONF_COLLECTION_TIME, DEFAULT_COLLECTION_TIME)),
                    CONF_HAS_GREEN_BIN: user_input.get(CONF_HAS_GREEN_BIN, False),
                    CONF_KERBSIDE_ICON: user_input.get(CONF_KERBSIDE_ICON, DEFAULT_KERBSIDE_ICON),
                    CONF_KERBSIDE_ALERT_HOURS: user_input.get(CONF_KERBSIDE_ALERT_HOURS, DEFAULT_KERBSIDE_ALERT_HOURS),
                    CONF_SUBURB: self._selected_suburb,
                    CONF_STREET_NAME: self._selected_street,
                    CONF_HOUSE_NUMBER: selected_house,
                }
                title = f"{selected_house} {self._selected_street}, {self._selected_suburb}"
                return self.async_create_entry(title=title, data=entry_data)

        # Use defaults for first run
        defaults = {
            CONF_SENSOR_NAME: self._provider.default_sensor_name,
            CONF_ICON: DEFAULT_ICON,
            CONF_RECYCLE_ICON: DEFAULT_RECYCLE_ICON,
            CONF_ALERT_HOURS: DEFAULT_ALERT_HOURS,
            CONF_COLLECTION_TIME: DEFAULT_COLLECTION_TIME,
            CONF_HAS_GREEN_BIN: False,
            CONF_ENABLE_BIN_SENSORS: True,
            CONF_ENABLE_KERBSIDE: False,
            CONF_ENABLE_CALENDAR: False,
        }

        house_schema = vol.Schema(
            {
                vol.Required(CONF_HOUSE_NUMBER): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=sorted(house_map.keys(), key=house_sort_key),
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_SENSOR_NAME, default=defaults.get(CONF_SENSOR_NAME, DEFAULT_SENSOR_NAME)): selector.TextSelector(),
            }
        ).extend(_options_schema(defaults, self._provider.supports_kerbside).schema)

        return self.async_show_form(
            step_id="property",
            data_schema=house_schema,
            errors=errors,
            description_placeholders={
                "suburb": self._selected_suburb,
                "street": self._selected_street,
            },
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle reconfiguration of an existing entry."""
        self._config_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        errors: dict[str, str] = {}
        defaults = {**self._config_entry.data, **self._config_entry.options}

        if user_input is not None and _no_sensors_selected(
            user_input, defaults, _entry_provider(self._config_entry).supports_kerbside
        ):
            errors["base"] = "no_sensors_selected"
            defaults = {**defaults, **user_input}
        elif user_input is not None:
            entry_data = {**self._config_entry.data, **user_input}
            if CONF_COLLECTION_TIME in entry_data:
                entry_data[CONF_COLLECTION_TIME] = _strip_seconds(entry_data[CONF_COLLECTION_TIME])
            return self.async_update_reload_and_abort(
                self._config_entry,
                data=entry_data,
            )

        reconfigure_schema = vol.Schema(
            {
                vol.Optional(CONF_SENSOR_NAME, default=defaults.get(CONF_SENSOR_NAME, DEFAULT_SENSOR_NAME)): selector.TextSelector(),
            }
        ).extend(_options_schema(defaults, _entry_provider(self._config_entry).supports_kerbside).schema)

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=reconfigure_schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> BneWasteOptionsFlow:
        """Return the options flow handler."""
        return BneWasteOptionsFlow(config_entry)

class BneWasteOptionsFlow(config_entries.OptionsFlow):
    """Handle options (reconfigure) for Brisbane Bin Day Sensor."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialise options flow."""
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage all sensor options on a single page."""
        errors: dict[str, str] = {}
        defaults = {**self._config_entry.data, **self._config_entry.options}

        if user_input is not None and _no_sensors_selected(
            user_input, defaults, _entry_provider(self._config_entry).supports_kerbside
        ):
            errors["base"] = "no_sensors_selected"
            defaults = {**defaults, **user_input}
        elif user_input is not None:
            if CONF_COLLECTION_TIME in user_input:
                user_input[CONF_COLLECTION_TIME] = _strip_seconds(user_input[CONF_COLLECTION_TIME])
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_options_schema(defaults, _entry_provider(self._config_entry).supports_kerbside),
            errors=errors,
        )
