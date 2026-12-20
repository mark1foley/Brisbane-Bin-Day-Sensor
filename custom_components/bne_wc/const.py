"""Constants for the Brisbane Bin Day Sensor integration (Brisbane region councils)."""

DOMAIN = "bne_wc"

# ── Config entry keys ────────────────────────────────────────────────────────

CONF_COUNCIL                = "council"
CONF_SENSOR_NAME            = "name"
CONF_PROPERTY_NUMBER        = "property_number"
CONF_SUBURB                 = "suburb"
CONF_STREET_NAME            = "street_name"
CONF_HOUSE_NUMBER           = "house_number"
CONF_ICON                   = "icon"
CONF_RECYCLE_ICON           = "recycle_icon"
CONF_KERBSIDE_ICON          = "kerbside_icon"
CONF_ALERT_HOURS            = "alert_hours"
CONF_KERBSIDE_ALERT_HOURS   = "kerbside_alert_hours"
CONF_HAS_GREEN_BIN          = "has_green_bin"
CONF_COLLECTION_TIME        = "collection_time"
CONF_ENABLE_KERBSIDE        = "enable_kerbside"
CONF_ENABLE_BIN_SENSORS     = "enable_bin_sensors"     # Missing in older entries = True
CONF_ENABLE_CALENDAR        = "enable_calendar"        # Missing in older entries = False

# Legacy (config entry version 1) keys – removed by async_migrate_entry
LEGACY_TABLE_KEYS           = ("waste_days_table", "waste_weeks_table", "kerbside_table")

# ── Sensor attribute keys ────────────────────────────────────────────────────

ATTR_PROPERTY_NUMBER                = "property_number"
ATTR_SUBURB                         = "suburb"
ATTR_STREET                         = "street_name"
ATTR_HOUSE_NUMBER                   = "house_number"
ATTR_COLLECTION_DAY                 = "collection_day"
ATTR_COLLECTION_ZONE                = "collection_zone"
ATTR_NEXT_COLLECTION_DATE           = "next_collection_date"
ATTR_NEXT_KERBSIDE_COLLECTION_DATE  = "next_kerbside_collection_date"
ATTR_NEXT_KERBSIDE_ON_FOOTPATH_DATE = "next_kerbside_on_footpath_date"
ATTR_KERBSIDE_DUE_IN                = "kerbside_due_in"
ATTR_KERBSIDE_ALERT_HOURS           = "kerbside_alert_hours"
ATTR_DUE_IN                         = "due_in"
ATTR_ALERT_HOURS                    = "alert_hours"
ATTR_EXTRA_BIN                      = "extra_bin"
ATTR_RECYCLE_WEEK                   = "recycle_week"
ATTR_LAST_UPDATE_FAILED             = "last_update_failed"

# ── Defaults ─────────────────────────────────────────────────────────────────

DEFAULT_COUNCIL             = "brisbane"     # Council for version 1 entries (Brisbane only)

DEFAULT_SENSOR_NAME         = "Brisbane Bin Day"
DEFAULT_ICON                = "mdi:trash-can"
DEFAULT_RECYCLE_ICON        = "mdi:recycle"
DEFAULT_KERBSIDE_ICON       = "mdi:truck"
DEFAULT_CALENDAR_ICON       = "mdi:calendar-clock"
DEFAULT_ALERT_HOURS         = 12
DEFAULT_KERBSIDE_ALERT_HOURS = 168              # Kerbside collections are annual and require prep so longer alert time
DEFAULT_COLLECTION_TIME     = "05:00"

# ── Misc ─────────────────────────────────────────────────────────────────────

HOUR_SECONDS = 3600
