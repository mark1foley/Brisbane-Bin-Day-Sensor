<p align="center">
  <img src="custom_components/bne_wc/brand/icon.png" alt="Brisbane Bin Day Sensor Logo" width="256">
</p>

# Brisbane Bin Day Sensor

This project creates two new Home Assistant binary sensors that provide details of bin collections in the Brisbane area.  One sensor is for the "normal" (or optionally green bin) week while the other is for the recycle (yellow bin) week.  Two sensors are used to enable the creation of alerts in Home Assistant with names specific to the weeks.

If desired, a third optional sensor can be created for the annual kerbside collections which can also be used for alerts.

Since v3.3.1 an optional collection calendar can also be created, showing upcoming collections in the Home Assistant Calendar.

Multiple properties can be configured by adding additional services, each with their own sensor name and settings.

While most Councils provide details of their waste collection schedules via their Open Data portals there is no consistency or standards in how the data is structured (especially when it comes to the recycle week determination).  Therefore, it is not possible to create a generic sensor but you are welcome to fork this code and customize it for your particular Council.

## Supported Councils

The integration only uses data that each Council publishes itself through a documented open data API – no screen scraping and no third-party services.

| Council                    | Normal / Recycle sensors | Kerbside sensor | Collection calendar | Supported since | Details                                                                                      |
| -------------------------- | ------------------------ | --------------- | ------------------- | --------------- | -------------------------------------------------------------------------------------------- |
| Brisbane City Council      | ✓                       | ✓              | ✓ (incl. kerbside) | 1.20220507.01   | [Wiki](https://github.com/mark1foley/Brisbane-Bin-Day-Sensor/wiki/Brisbane-City-Council)      |
| Logan City Council         | ✓                       | Not supported   | ✓                  | v3.1.1          | [Wiki](https://github.com/mark1foley/Brisbane-Bin-Day-Sensor/wiki/Logan-City-Council)         |
| City of Moreton Bay        | ✓                       | Not supported   | ✓                  | v3.1.1          | [Wiki](https://github.com/mark1foley/Brisbane-Bin-Day-Sensor/wiki/City-of-Moreton-Bay)        |
| Toowoomba Regional Council | ✓                       | Not supported   | ✓                  | v3.2.1          | [Wiki](https://github.com/mark1foley/Brisbane-Bin-Day-Sensor/wiki/Toowoomba-Regional-Council) |

The collection calendar is available for all supported Councils since v3.3.1.

### My Council isn't supported

Other Councils will be added when they publish their waste collection data through a documented open data API. If your Council doesn't, please ask them to – it helps to point out that neighbouring Councils already do.

More information on the status of each of the Councils in the South East Queensland region can be found in the [Wiki](https://github.com/mark1foley/Brisbane-Bin-Day-Sensor/wiki).

## Installation (HACS) - Recommended

1. Click the button below to open the repository in HACS:

  [![Open your Home Assistant instance and open a repository inside the HACS dialog.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mark1foley&repository=Brisbane-Bin-Day-Sensor&category=integration)

2. Click **Download**.
3. Restart Home Assistant.

## Installation (Manual)

1. Download this repository as a ZIP (green button, top right) and unzip the archive
2. Copy `/custom_components/bne_wc` to your `<config_dir>/custom_components/` directory
   * You will need to create the `custom_components` folder if it does not exist
   * On Hassio the final location will be `/config/custom_components/bne_wc`
   * On Hassbian the final location will be `/home/homeassistant/.homeassistant/custom_components/bne_wc`

## Configuration

All configuration is GUI based.

![screenshot](Configuration.png)

1. Click the button below to start setup:

  [![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=bne_wc)

2. Select your *Council* then click **Submit**.
3. Select your *Suburb* then click **Submit**.
4. Select your *Street* then click **Submit**.
5. Select your *House Number*, optionally set a *Sensor Name* (defaults to "Brisbane Bin Day"), choose which sensors you would like (Bin Collection Sensors, Kerbside Collection Sensor and/or Collection Calendar), and set any other preferences, then click **Submit**.

At least one of the Bin Collection Sensors, Kerbside Collection Sensor or Collection Calendar must be selected. The Collection Calendar is off by default.

You should then see details of the service created.

### Adding a Second Property

To monitor a second property, click **Add Service** and repeat the configuration steps above, giving the new service a distinct *Sensor Name* (e.g. "Mum's Place") so the sensors are easy to tell apart.

### Reconfiguring an Existing Service

To update settings for an existing service (sensor name, icons, alert hours, collection calendar etc):

1. Go to **Settings -> Devices & Services -> Brisbane Bin Day Sensor**
2. Use the *Kebab* (3 Dots) menu and select **Reconfigure**

### Changing the Collection Address

To change the collection address for an existing service:

1. Remove the existing service using the *Kebab* (3 Dots) menu
2. Click **Add Service** to add the new address

## Sensor

The integration creates binary sensors with the name specified during configuration (default: "Brisbane Bin Day") with the following attributes.

- **name** (*String*): As specified in the configuration. The "recycle" week sensor has the suffix " (Recycle)"
- **Property Number** (*Integer*): As specified in the configuration
- **Alert Hours** (*Integer*): As specified in the configuration
- **Suburb** (*String*): Name of suburb returned from the Open Data website for the specified property
- **Street Name** (*String*): Name of street, road etc returned from the Open Data website for the specified property
- **House Number** (*String*): Lot/street number returned from the Open Data website for the specified property
- **Collection Day** (*String*): Collection day name (MONDAY, TUESDAY etc) for the specified property
- **Collection Zone** (*String*): Not populated since v3.0.2.  Will be depecated in a future release.
- **Next Collection Date** (*DateTime*): Date and time of the next collection for the specified property
- **Extra Bin** (*String*): Name of the extra bin to be put out for the next collection (either 'Yellow/Recycle' or 'Green/Garden')
- **Due In** (*Integer*): Number of hours until the next collection for the specified property
- **Recycle Week**: true/false to indicate if this is the "recycle" week sensor
- **icon** (*String*): As specified in the configuration, or default of mdi:trash-can
- **friendly_name** (*String*): As specified in the configuration

## Kerbside Sensor

If configured, the integration creates a sensor with the name specified in the configuration with the following attributes.

- **name** (*String*): As specified in the configuration. The kerbside sensor has the suffix " (Kerbside)"
- **Next Kerbside Collection Date** (*DateTime*): Date and time of the day kerbside items will actually be collected
- **Next Kerbside On Footpath Date** (*DateTime*): Date and time of the day kerbside items need to be on the footpath ready for collection
- **Kerbside Due In** (*Integer*): Number of hours until kerbside items need to be on the footpath for the specified property
- **Kerbside Alert Hours** (*Integer*): As specified in the configuration
- **icon** (*String*): As specified in the configuration, or default of mdi:truck
- **friendly_name** (*String*): As specified in the configuration

The state of the sensor will be set to 'off' unless the 'Kerbside Due In' attribute is less than or equal to the 'Kerbside Alert Hours' when it will be set to 'on'. The state will return to 'off' when the 'Kerbside Due In' attribute reaches 0. Note that 'Kerbside Due In' is calculated relative to the 'Next Kerbside On Footpath Date' and not the 'Next Kerbside Collection Date'.

## Collection Calendar

If *Create collection calendar* is selected, the integration creates a calendar for the service with the name specified in the configuration (e.g. `calendar.brisbane_bin_day`). Each service has its own calendar, and they can be shown together in the Home Assistant Calendar.

The calendar is read-only. Its events are calculated from the collection schedule (collection day, recycle week, green bin setting and kerbside dates), so nothing is stored and it can't get out of date.

- **Weekly collections** are one-hour events starting at the *Approximate collection time*:
  - 🔴🟡 Red & Yellow bins (recycle week)
  - 🔴🟢 Red & Green bins (green bin week, if *Property has green bin* is selected)
  - 🔴 Red bin (green bin week, if the property has no green bin)
- **Kerbside collections** (Brisbane only) are all-day events: "Kerbside: put items out" and "Kerbside collection". These are shown even if the Kerbside Collection Sensor is not enabled. Only the next kerbside collection is shown, as that is all the Council publishes.

The calendar entity has the following attributes, which always describe the next event (or the current event while it is in progress).

- **message** (*String*): Event title, e.g. "🔴🟡 Red & Yellow bins"
- **description** (*String*): e.g. "General waste and recycling"
- **start_time** (*DateTime*): Start of the event
- **end_time** (*DateTime*): End of the event
- **all_day** (*Boolean*): true for kerbside events

The state of the calendar is 'on' while an event is in progress (e.g. 05:00 to 06:00 on collection day) and 'off' at all other times. Unlike the binary sensors, the calendar does not turn on during the alert hours before a collection – it shows each collection at its collection time. For reminders, use the binary sensors, or a calendar trigger with an offset (see below).

Past events are calculated from the current schedule rather than historical records.

## Alerts

Home Assistant alerts that use notifications can be set up to monitor the state of the sensors. Here are some examples.

```yaml
  take_the_bin_out:
    name: Take the bin out (red bin only)
    entity_id: binary_sensor.brisbane_bin_day
    state: "on"
    repeat: 1
    can_acknowledge: false
    skip_first: false
    message: "Take the bin out (+ {{ state_attr('binary_sensor.brisbane_bin_day', 'extra_bin') }})!!!"
    notifiers:
      - persistent_notification
```

```yaml
  take_the_recycle_bin_out:
    name: Take the bins out (red + yellow bin)
    entity_id: binary_sensor.brisbane_bin_day_recycle
    state: "on"
    repeat: 60
    can_acknowledge: false
    skip_first: false
    notifiers:
      - persistent_notification
```

```yaml
  take_the_kerbside_collection_out:
    name: Take the kerbside collection items out
    entity_id: binary_sensor.brisbane_bin_day_kerbside
    state: "on"
    repeat: 60
    can_acknowledge: false
    skip_first: false
    notifiers:
      - persistent_notification
```

### Calendar Trigger

The collection calendar can be used for reminders with a calendar trigger. A negative offset fires before the event. For example, with a collection time of 05:00 this automation sends a notification at 19:00 the evening before:

```yaml
triggers:
  - trigger: calendar
    event: start
    entity_id: calendar.brisbane_bin_day
    offset: "-10:00:00"
actions:
  - action: notify.notify
    data:
      title: "Bins out tonight"
      message: "{{ trigger.calendar_event.summary }}"
```

## Reporting an Issue

1. Go to Settings->Devices and services->Brisbane Bin Day Sensor
2. Use the *Kebab* (3 Dots) menu in the upper right-hand corner to enable debug logging
3. Verify you're still having the issue
4. File an issue in this Github Repository containing your HA log (Developer section > Info > Load Full Home Assistant Log)
   * You can paste your log file at pastebin https://pastebin.com/ and submit a link.
   * Please include details about your setup (Pi, NUC, etc, docker?, HASSOS?)
   * The log file can also be found at `/<config_dir>/home-assistant.log`
