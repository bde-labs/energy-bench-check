"""The 20 fields the checker reads, their kinds, and the patterns they must match."""
import re
from decimal import Decimal
from typing import Tuple

FIELDS: Tuple[str, ...] = (
    "data_year", "id", "row_id", "reporting_status",
    "exempt_from_chicago_energy_rating", "chicago_energy_rating",
    "gross_floor_area_buildings_sq_ft", "year_built", "energy_star_score",
    "electricity_use_kbtu", "natural_gas_use_kbtu", "district_steam_use_kbtu",
    "district_chilled_water_use_kbtu", "all_other_fuel_use_kbtu",
    "site_eui_kbtu_sq_ft", "source_eui_kbtu_sq_ft",
    "total_ghg_emissions_metric_tons_co2e", "ghg_intensity_kg_co2e_sq_ft",
    "latitude", "longitude",
)

AREA = "gross_floor_area_buildings_sq_ft"
SITE_EUI = "site_eui_kbtu_sq_ft"
SOURCE_EUI = "source_eui_kbtu_sq_ft"
TOTAL_GHG = "total_ghg_emissions_metric_tons_co2e"
GHG_INTENSITY = "ghg_intensity_kg_co2e_sq_ft"
EXEMPT = "exempt_from_chicago_energy_rating"
RATING = "chicago_energy_rating"
SCORE = "energy_star_score"

FUELS: Tuple[str, ...] = FIELDS[9:14]
# A row "has values" when any of these ten fields is not empty.
VALUES: Tuple[str, ...] = FUELS + (SITE_EUI, SOURCE_EUI, TOTAL_GHG, GHG_INTENSITY, SCORE)
# Every field from chicago_energy_rating on holds a decimal or is empty.
DECIMALS: Tuple[str, ...] = FIELDS[5:]

STATUSES: Tuple[str, ...] = ("Submitted", "Submitted Data", "Not Submitted", "Exempt", "Not Covered 2024")
SUBMITTED: Tuple[str, ...] = ("Submitted", "Submitted Data")
NOT_REPORTED: Tuple[str, ...] = ("Not Submitted", "Exempt")
FLAGS: Tuple[str, ...] = ("", "true", "false")

YEAR_RE = re.compile(r"[0-9]{4}")
ID_RE = re.compile(r"[0-9]{1,12}")
ROW_ID_RE = re.compile(r"[0-9]{4}-[0-9]{1,12}")
DECIMAL_RE = re.compile(r"-?[0-9]{1,12}(\.[0-9]{1,20})?")
WHOLE_RE = re.compile(r"[0-9]{1,12}")

FIVE_PERCENT = Decimal("0.05")
RATIO_GAP = Decimal("0.02")
SOURCE_GAP = Decimal("0.05")
SCORE_RANGE = (1, 100)
FIRST_YEAR = 1800
LAT_BOX = (Decimal("41.6"), Decimal("42.1"))
LON_BOX = (Decimal("-87.95"), Decimal("-87.5"))
