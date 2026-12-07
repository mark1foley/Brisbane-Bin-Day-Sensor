"""City of Moreton Bay.

Data: "MBRC Property Waste Collections" hosted feature layer (MBRC_Waste),
published by the City of Moreton Bay on its ArcGIS Online datahub
(datahub.moretonbay.qld.gov.au). One row per land parcel, identified by lot
and plan. Council discontinued its kerbside large item service in 2022,
so there is no kerbside sensor.

Recycling week: Council does not publish which calendar week is "WEEK 1".
The anchor below was derived from Council's bin-day lookup and checked on
6 December 2026 against six properties across both weeks, four collection
days and suburban, town and rural areas. Replace it if Council publishes a
reference date.
"""
from datetime import date

from .arcgis import ArcGisCouncil, ArcGisProvider

MORETON_BAY = ArcGisCouncil(
    council_id="moreton_bay",
    name="City of Moreton Bay",
    unique_id_prefix="mbrc_",
    default_sensor_name="Moreton Bay Bin Day",
    url=(
        "https://services-ap1.arcgis.com/152ojN3Ts9H3cdtl/arcgis/rest/services"
        "/MBRC_Waste/FeatureServer/0"
    ),
    suburb_field="Suburb",
    street_field="Road",
    house_field="House_No",
    day_field="Bin_Day",               # e.g. "FRIDAY"
    week_field="Recycle_Week",         # "WEEK 1" / "WEEK 2"
    key_fields=("lot", "plan_"),       # Stored as "lot/plan", e.g. "11/RP215514"
    week1_anchor=date(2026, 7, 13),    # Derived and verified (see above)
    extra_where="ADDRESS IS NOT NULL", # Excludes common property (lot CP) rows
)


class MoretonBayProvider(ArcGisProvider):
    """City of Moreton Bay."""

    council_id = MORETON_BAY.council_id
    name = MORETON_BAY.name

    def __init__(self) -> None:
        super().__init__(MORETON_BAY)
