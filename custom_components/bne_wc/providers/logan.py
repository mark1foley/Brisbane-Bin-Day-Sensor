"""Logan City Council.

Data: "Logan City Bin Collection" hosted feature layer, published by Logan City
Council on its ArcGIS Online open data hub (data-logancity.opendata.arcgis.com).

Recycling week: the dataset description states that "Week 1 coincides with the
week starting Sunday 10/7/2016 and Week 2 coincides with the week starting
Sunday 03/07/2016". Logan weeks run Sunday to Saturday, while this integration
works in Monday-to-Sunday weeks, so the anchor is Monday 11/7/2016 – the first
collection day of Logan's Week 1 (collections are Monday–Friday).

Kerbside: Logan publishes its kerbside clean-up schedule only as a CSV file,
not through a query API, so the kerbside sensor is not supported for Logan.
"""
from datetime import date

from .arcgis import ArcGisCouncil, ArcGisProvider

LOGAN = ArcGisCouncil(
    council_id="logan",
    name="Logan City Council",
    unique_id_prefix="logan_",
    default_sensor_name="Logan Bin Day",
    url=(
        "https://services5.arcgis.com/ZUCWDRj8F77Xo351/arcgis/rest/services"
        "/Logan_City_Bin_Collection/FeatureServer/0"
    ),
    suburb_field="Suburb",
    street_field="Street",
    house_field="Start_House_Number",
    day_field="Collection_Day",        # e.g. "TUE"
    week_field="Recycling_Week",       # "Week 1" / "Week 2"
    key_fields=("Property_Key",),
    week1_anchor=date(2016, 7, 11),    # Monday of Council's published Week 1 (see above)
)


class LoganProvider(ArcGisProvider):
    """Logan City Council."""

    council_id = LOGAN.council_id
    name = LOGAN.name

    def __init__(self) -> None:
        super().__init__(LOGAN)
