"""Offline tests. Every building here is made up; no real City of Chicago row is used."""
import io
import json
import unittest
from typing import Dict, List, Optional, Tuple

from energy_bench_check.cli import FOOTER, USAGE, main
from energy_bench_check.fields import FIELDS

FUEL = "(electricity + natural gas + district steam + district chilled water + other fuel) / floor area"
GHG = "total emissions * 1000 / floor area"
EMPTY_VALUES = {f: "" for f in (
    "electricity_use_kbtu", "natural_gas_use_kbtu", "district_steam_use_kbtu",
    "district_chilled_water_use_kbtu", "all_other_fuel_use_kbtu", "site_eui_kbtu_sq_ft",
    "source_eui_kbtu_sq_ft", "total_ghg_emissions_metric_tons_co2e", "ghg_intensity_kg_co2e_sq_ft",
    "energy_star_score")}

# Six invented buildings with ids 900001 to 900006. Every value is fictional,
# and the intensities of rows 1 to 4 agree exactly with their fuel, emissions and area.
# (year, status, flag, rating, area, electricity, gas, steam, chilled, other,
#  site EUI, source EUI, total GHG, GHG intensity, score, year built)
ORDER = ("data_year", "id", "row_id", "reporting_status", "exempt_from_chicago_energy_rating",
         "chicago_energy_rating", "gross_floor_area_buildings_sq_ft", "electricity_use_kbtu",
         "natural_gas_use_kbtu", "district_steam_use_kbtu", "district_chilled_water_use_kbtu",
         "all_other_fuel_use_kbtu", "site_eui_kbtu_sq_ft", "source_eui_kbtu_sq_ft",
         "total_ghg_emissions_metric_tons_co2e", "ghg_intensity_kg_co2e_sq_ft", "energy_star_score",
         "year_built", "latitude", "longitude")
BASE: List[Dict[str, str]] = []
for _n, _v in enumerate([
        ("2020", "Submitted", "false", "3", "10000", "300000", "200000", "", "", "",
         "50.0", "80.0", "40.0", "4.0", "75", "1990"),
        ("2021", "Submitted", "false", "2.5", "20000", "500000", "300000", "200000", "", "",
         "50.0", "120.5", "100", "5.0", "60", "1975"),
        ("2022", "Submitted", "false", "4", "5000", "150000", "", "", "25000", "",
         "35.0", "70.0", "12.5", "2.5", "90", "2005"),
        ("2023", "Submitted", "false", "0", "8000", "", "400000", "", "", "40000",
         "55.0", "60.5", "24", "3.0", "1", "2023"),
        ("2019", "Not Submitted", "", "", "", "", "", "", "", "",
         "", "", "", "", "", ""),
        ("2018", "Exempt", "true", "", "15000", "", "", "", "", "",
         "", "", "", "", "", "1920.00"),
], start=1):
    _id = str(900000 + _n)
    BASE.append(dict(zip(ORDER, (_v[0], _id, _v[0] + "-" + _id) + _v[1:] + ("41.88", "-87.63"))))


def rows(changes: Optional[Dict[int, Dict[str, str]]] = None) -> List[Dict[str, str]]:
    out = [dict(r) for r in BASE]
    for i, change in (changes or {}).items():
        out[i - 1].update(change)
    return out


def to_csv(table: List[Dict[str, str]], header: Optional[List[str]] = None) -> bytes:
    names = header if header is not None else list(FIELDS)
    lines = [",".join(names)]
    for r in table:
        lines.append(",".join('"%s"' % r.get(n, "") if r.get(n, "") != "" else "" for n in names))
    return ("\n".join(lines) + "\n").encode("utf-8")


def run(data: bytes, name: str = "t.csv", extra: Optional[List[str]] = None) -> Tuple[int, str, str]:
    def opener(path: str) -> io.BytesIO:
        if path != name:
            raise AssertionError(path)
        return io.BytesIO(data)
    out, err = io.StringIO(), io.StringIO()
    code = main((extra or []) + [name], out, err, opener)
    return code, out.getvalue(), err.getvalue()


def findings(text: str) -> List[str]:
    """Finding lines without the file name and without the file-level info lines."""
    keep = []
    for line in text.splitlines():
        if line.startswith("t.csv ") or line.startswith("t.json "):
            rest = line.split(" ", 1)[1]
            if not rest.startswith("- "):
                keep.append(rest)
    return keep


def infos(text: str) -> List[str]:
    """The file-level info lines without the file name."""
    return [line.split(" ", 2)[2] for line in text.splitlines() if line.startswith(("t.csv - ", "t.json - "))]


LAYOUT_CLEAN = ("layout info: 6 rows; by data_year: 2018=1 2019=1 2020=1 2021=1 2022=1 2023=1; "
                "by reporting_status: Exempt=1 Not Submitted=1 Submitted=4")
INFO_CLEAN = [
    LAYOUT_CLEAN,
    "site-eui info: 0 of 4 tested rows differ by more than half a unit of the last digit; "
    "0 by more than 5%; over 5% by data_year: none",
    "ghg-intensity info: 0 of 4 tested rows differ by more than half a unit of the last digit; "
    "0 by more than 5%; over 5% by data_year: none",
    "area-fit info: 0 rows; by data_year: none",
    "values info: exempt_from_chicago_energy_rating is empty on 1 rows; by data_year: 2019=1",
]


class RowTests(unittest.TestCase):
    def test_clean_rows_only_info(self) -> None:
        code, out, err = run(to_csv(rows()))
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, "\n".join(["t.csv - " + line for line in INFO_CLEAN] + [
            "result errors=0 warnings=0 infos=5",
            "counts area-fit=1 ghg-intensity=1 layout=1 site-eui=1 values=1",
            FOOTER]) + "\n")

    def test_site_eui_ten_percent_high(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"site_eui_kbtu_sq_ft": "55.0"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 site-eui warning: site_eui_kbtu_sq_ft is 55.0 but %s = 50.000 (ratio 1.100)" % FUEL])
        self.assertIn("site-eui info: 1 of 4 tested rows differ by more than half a unit of the last digit; "
                      "1 by more than 5%; over 5% by data_year: 2020=1", infos(out))

    def test_ghg_intensity_ten_percent_low(self) -> None:
        code, out, _ = run(to_csv(rows({2: {"ghg_intensity_kg_co2e_sq_ft": "4.5"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2021-900002 ghg-intensity warning: ghg_intensity_kg_co2e_sq_ft is 4.5 but %s = 5.000 (ratio 0.900)"
            % GHG])
        self.assertIn("ghg-intensity info: 1 of 4 tested rows differ by more than half a unit of the last digit; "
                      "1 by more than 5%; over 5% by data_year: 2021=1", infos(out))

    def test_half_unit_of_last_digit(self) -> None:
        # Row 3 computes 35.04, row 4 55.5 and row 2 50.01, all within half a unit of the
        # last digit; row 1 GHG computes 4.004. The second run moves rows 1 to 3 past it.
        changes = {3: {"electricity_use_kbtu": "150200"},
                   4: {"natural_gas_use_kbtu": "404000", "site_eui_kbtu_sq_ft": "55"},
                   2: {"electricity_use_kbtu": "500200", "site_eui_kbtu_sq_ft": "50"},
                   1: {"total_ghg_emissions_metric_tons_co2e": "40.04", "ghg_intensity_kg_co2e_sq_ft": "4.00"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [])
        changes[3]["site_eui_kbtu_sq_ft"] = "35.2"
        changes[2]["electricity_use_kbtu"] = "510200"
        changes[1]["ghg_intensity_kg_co2e_sq_ft"] = "4.01"
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(findings(out), [
            "2020-900001 ghg-intensity warning: ghg_intensity_kg_co2e_sq_ft is 4.01 but %s = 4.0040 (ratio 1.001)"
            % GHG,
            "2021-900002 site-eui warning: site_eui_kbtu_sq_ft is 50 but %s = 50.51 (ratio 0.990)" % FUEL,
            "2022-900003 site-eui warning: site_eui_kbtu_sq_ft is 35.2 but %s = 35.040 (ratio 1.005)" % FUEL,
        ])

    def test_area_fit_twenty_percent(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"site_eui_kbtu_sq_ft": "60.0", "ghg_intensity_kg_co2e_sq_ft": "4.8"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 site-eui warning: site_eui_kbtu_sq_ft is 60.0 but %s = 50.000 (ratio 1.200)" % FUEL,
            "2020-900001 ghg-intensity warning: ghg_intensity_kg_co2e_sq_ft is 4.8 but %s = 4.000 (ratio 1.200)"
            % GHG,
            "2020-900001 area-fit warning: both intensities fit a floor area of 8333 sq ft, not the published 10000 "
            "(published / implied 1.200 by site EUI, 1.200 by GHG intensity); "
            "the tool cannot tell which column is wrong",
        ])
        self.assertIn("area-fit info: 1 rows; by data_year: 2020=1", infos(out))

    def test_area_fit_needs_close_ratios(self) -> None:
        # Row 2: ratios 1.20 and 1.22 (gap exactly 0.02, area-fit). Row 3: 1.20 and 1.23 (no).
        # Row 4: 1.04 and 1.06 (gap 0.02, but one is within 5%, no). Row 1: zero emissions (no).
        changes = {2: {"site_eui_kbtu_sq_ft": "60.0", "ghg_intensity_kg_co2e_sq_ft": "6.1"},
                   3: {"site_eui_kbtu_sq_ft": "42.0", "ghg_intensity_kg_co2e_sq_ft": "3.075"},
                   4: {"site_eui_kbtu_sq_ft": "57.2", "ghg_intensity_kg_co2e_sq_ft": "3.18"},
                   1: {"site_eui_kbtu_sq_ft": "60.0", "total_ghg_emissions_metric_tons_co2e": "0",
                       "ghg_intensity_kg_co2e_sq_ft": "4.8"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        fits = [line for line in findings(out) if " area-fit " in line]
        self.assertEqual(fits, [
            "2021-900002 area-fit warning: both intensities fit a floor area of 16667 sq ft, not the published 20000 "
            "(published / implied 1.200 by site EUI, 1.220 by GHG intensity); "
            "the tool cannot tell which column is wrong"])
        self.assertEqual(len(findings(out)), 9)
        self.assertIn("area-fit info: 1 rows; by data_year: 2021=1", infos(out))

    def test_intensity_skips(self) -> None:
        # No area, a zero area, no fuel at all, no stated EUI: nothing to compare.
        changes = {1: {"gross_floor_area_buildings_sq_ft": "", "site_eui_kbtu_sq_ft": "79.0"},
                   2: {"gross_floor_area_buildings_sq_ft": "0"},
                   3: {"electricity_use_kbtu": "", "district_chilled_water_use_kbtu": ""},
                   4: {"site_eui_kbtu_sq_ft": ""}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), ["2021-900002 values warning: gross_floor_area_buildings_sq_ft is 0"])
        self.assertIn("site-eui info: 0 of 0 tested rows differ by more than half a unit of the last digit; "
                      "0 by more than 5%; over 5% by data_year: none", infos(out))
        self.assertIn("ghg-intensity info: 0 of 2 tested rows differ by more than half a unit of the last digit; "
                      "0 by more than 5%; over 5% by data_year: none", infos(out))

    def test_over_five_percent_summary(self) -> None:
        # Row 4 is exactly 5% high: a finding, but not over 5%. Row 3 has zero fuel: no ratio.
        changes = {1: {"site_eui_kbtu_sq_ft": "55.0"},
                   4: {"site_eui_kbtu_sq_ft": "57.75"},
                   3: {"electricity_use_kbtu": "0", "district_chilled_water_use_kbtu": "0"},
                   2: {"ghg_intensity_kg_co2e_sq_ft": "4.5"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 site-eui warning: site_eui_kbtu_sq_ft is 55.0 but %s = 50.000 (ratio 1.100)" % FUEL,
            "2021-900002 ghg-intensity warning: ghg_intensity_kg_co2e_sq_ft is 4.5 but %s = 5.000 (ratio 0.900)"
            % GHG,
            "2022-900003 site-eui warning: site_eui_kbtu_sq_ft is 35.0 but %s = 0.000 (ratio none)" % FUEL,
            "2023-900004 site-eui warning: site_eui_kbtu_sq_ft is 57.75 but %s = 55.0000 (ratio 1.050)" % FUEL,
        ])
        self.assertIn("site-eui info: 3 of 4 tested rows differ by more than half a unit of the last digit; "
                      "1 by more than 5%; over 5% by data_year: 2020=1", infos(out))
        self.assertIn("ghg-intensity info: 1 of 4 tested rows differ by more than half a unit of the last digit; "
                      "1 by more than 5%; over 5% by data_year: 2021=1", infos(out))

    def test_over_five_percent_counted_within_rounding_tolerance(self) -> None:
        changes = {1: {"total_ghg_emissions_metric_tons_co2e": "1", "ghg_intensity_kg_co2e_sq_ft": "0"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [])
        self.assertIn("ghg-intensity info: 0 of 4 tested rows differ by more than half a unit of the last digit; "
                      "1 by more than 5%; over 5% by data_year: 2020=1", infos(out))

    def test_status_values(self) -> None:
        changes = {5: {"site_eui_kbtu_sq_ft": "50.0"},
                   6: {"electricity_use_kbtu": "1000", "natural_gas_use_kbtu": "2"},
                   1: dict(EMPTY_VALUES),
                   2: dict(EMPTY_VALUES, reporting_status="Submitted Data")}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 values warning: reporting_status is Submitted but no value field is set",
            "2021-900002 values warning: reporting_status is Submitted Data but no value field is set",
            "2019-900005 values warning: reporting_status is Not Submitted but 1 value fields are set",
            "2018-900006 values warning: reporting_status is Exempt but 2 value fields are set",
        ])
        self.assertEqual(infos(out)[:2], [
            "layout info: 6 rows; by data_year: 2018=1 2019=1 2020=1 2021=1 2022=1 2023=1; "
            "by reporting_status: Exempt=1 Not Submitted=1 Submitted=3 Submitted Data=1",
            "layout info: reporting_status 'Submitted Data' appears on 1 rows; it is treated like 'Submitted'"])

    def test_negative_values(self) -> None:
        changes = {5: {"gross_floor_area_buildings_sq_ft": "-100"},
                   6: {"district_steam_use_kbtu": "-2.5"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2019-900005 values warning: gross_floor_area_buildings_sq_ft is negative (-100)",
            "2018-900006 values warning: reporting_status is Exempt but 1 value fields are set",
            "2018-900006 values warning: district_steam_use_kbtu is negative (-2.5)",
        ])

    def test_source_below_site(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"source_eui_kbtu_sq_ft": "49.94"},
                                        2: {"source_eui_kbtu_sq_ft": "49.95"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 values warning: source_eui_kbtu_sq_ft 49.94 is below site_eui_kbtu_sq_ft 50.0 by more than 0.05"])

    def test_energy_star_score(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"energy_star_score": "0"}, 2: {"energy_star_score": "101"},
                                        3: {"energy_star_score": "50.5"}, 4: {"energy_star_score": "100.00"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 values warning: energy_star_score 0 is not a whole number from 1 to 100",
            "2021-900002 values warning: energy_star_score 101 is not a whole number from 1 to 100",
            "2022-900003 values warning: energy_star_score 50.5 is not a whole number from 1 to 100",
        ])
        code, out, _ = run(to_csv(rows({1: {"energy_star_score": "75.0"}, 2: {"energy_star_score": "1.0"},
                                        3: {"energy_star_score": "0.0"}, 4: {"energy_star_score": "-5.0"}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2022-900003 values warning: energy_star_score 0.0 is not a whole number from 1 to 100",
            "2023-900004 values warning: energy_star_score -5.0 is not a whole number from 1 to 100",
        ])

    def test_rating_on_exempt_row(self) -> None:
        code, out, _ = run(to_csv(rows({6: {"chicago_energy_rating": "2"}, 1: {"chicago_energy_rating": ""}})))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2018-900006 values warning: chicago_energy_rating is set but exempt_from_chicago_energy_rating is true"])

    def test_coordinates(self) -> None:
        changes = {1: {"latitude": "42.2"}, 2: {"longitude": ""},
                   3: {"latitude": "41.6", "longitude": "-87.95"}, 4: {"latitude": "42.1", "longitude": "-87.5"},
                   5: {"latitude": "", "longitude": ""}, 6: {"longitude": "-87.96"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        box = "latitude or longitude is outside the Chicago box 41.6 to 42.1, -87.95 to -87.5"
        self.assertEqual(findings(out), [
            "2020-900001 values warning: " + box,
            "2021-900002 values warning: only one of latitude and longitude is present",
            "2018-900006 values warning: " + box,
        ])
        self.assertNotIn("42.2", out)

    def test_year_built(self) -> None:
        changes = {1: {"year_built": "1799"}, 2: {"year_built": "1800"}, 3: {"year_built": "2023"},
                   5: {"year_built": "2019.00"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [
            "2020-900001 values warning: year_built 1799 is before 1800",
            "2022-900003 values warning: year_built 2023 is after data_year 2022",
        ])

    def test_exempt_flag_empty_info(self) -> None:
        code, out, _ = run(to_csv(rows({1: {"exempt_from_chicago_energy_rating": ""},
                                        4: {"exempt_from_chicago_energy_rating": ""}})))
        self.assertEqual((code, findings(out)), (0, []))
        self.assertEqual(infos(out)[-1], "values info: exempt_from_chicago_energy_rating is empty on 3 rows; "
                                         "by data_year: 2019=1 2020=1 2023=1")

    def test_repeated_row_id_is_layout(self) -> None:
        code, out, _ = run(to_csv(rows({2: {"data_year": "2020", "id": "900001", "row_id": "2020-900001"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), ["2020-900001 layout error: row_id repeats an earlier row"])

    def test_row_id_mismatch_is_layout(self) -> None:
        code, out, _ = run(to_csv(rows({3: {"row_id": "2021-900003"}, 4: {"row_id": "X-900004"},
                                        5: {"row_id": "2019-900006"}})))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "2021-900003 layout error: row_id is not <data_year>-<id>",
            "row4 layout error: row_id is not four digits, a hyphen and 1 to 12 digits",
            "2019-900006 layout error: row_id is not <data_year>-<id>",
        ])

    def test_bad_values_are_layout(self) -> None:
        # A field that fails layout skips every test that needs it: rows 4 and 6 have a wrong
        # EUI but no site-eui finding, because a floor area or a fuel is not a decimal.
        changes = {1: {"data_year": "20a0"}, 2: {"id": ""}, 3: {"reporting_status": "submitted"},
                   4: {"exempt_from_chicago_energy_rating": "yes", "gross_floor_area_buildings_sq_ft": "1e3",
                       "site_eui_kbtu_sq_ft": "99.0", "source_eui_kbtu_sq_ft": "120.0"},
                   5: {"latitude": ".5", "year_built": "1700s"},
                   6: {"electricity_use_kbtu": "+5", "natural_gas_use_kbtu": " 5", "district_steam_use_kbtu": "1,000",
                       "district_chilled_water_use_kbtu": "1000", "site_eui_kbtu_sq_ft": "1.0"}}
        code, out, _ = run(to_csv(rows(changes)))
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "2020-900001 layout error: data_year is not four digits",
            "2021-900002 layout error: id is not 1 to 12 digits",
            "2022-900003 layout error: reporting_status is not one of the five known spellings",
            "2023-900004 layout error: exempt_from_chicago_energy_rating is not empty, true or false",
            "2023-900004 layout error: gross_floor_area_buildings_sq_ft is not a decimal",
            "2019-900005 layout error: year_built is not a decimal",
            "2019-900005 layout error: latitude is not a decimal",
            "2018-900006 layout error: electricity_use_kbtu is not a decimal",
            "2018-900006 layout error: natural_gas_use_kbtu is not a decimal",
            "2018-900006 layout error: district_steam_use_kbtu is not a decimal",
        ])
        self.assertEqual(infos(out)[0], "layout info: 6 rows; by data_year: 2018=1 2019=1 2021=1 2022=1 2023=1 ?=1; "
                                        "by reporting_status: Exempt=1 Not Submitted=1 Submitted=3")

    def test_row_length_mismatch(self) -> None:
        data = to_csv(rows()) + b'"2024","900007","2024-900007"\n'
        code, out, _ = run(data)
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), ["row7 layout error: row has 3 fields but the header has 20"])
        self.assertEqual(infos(out)[0], "layout info: 7 rows; by data_year: 2018=1 2019=1 2020=1 2021=1 2022=1 2023=1 ?=1; "
                                        "by reporting_status: Exempt=1 Not Submitted=1 Submitted=4")


class InputTests(unittest.TestCase):
    def test_missing_field_exit_2(self) -> None:
        header = [f for f in FIELDS if f not in ("row_id", "site_eui_kbtu_sq_ft")]
        code, out, err = run(to_csv(rows(), header))
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(err, "t.csv: input error: the header lacks row_id, site_eui_kbtu_sq_ft\n")

    def test_input_errors(self) -> None:
        good = to_csv(rows())
        cases = [
            (b"", "the file is empty"),
            (good.replace(b"latitude,longitude\n", b"latitude,longitude,longitude\n", 1),
             "the header repeats longitude"),
            (good.replace(b"900003", b"900\x00003", 1), "the file contains a NUL character"),
            (good.replace(b"900003", b"900\xff003", 1), "the file is not UTF-8 text"),
            (good + b'"x\n', "CSV parse error on line 8"),
        ]
        for data, reason in cases:
            with self.subTest(reason=reason):
                code, out, err = run(data)
                self.assertEqual((code, out, err), (2, "", "t.csv: input error: %s\n" % reason))

    def test_bom_and_extra_columns(self) -> None:
        header = list(FIELDS) + ["property_name", "water_use_kgal"]
        table = rows()
        for r in table:
            r["property_name"] = "Example Tower"
            r["water_use_kgal"] = "not a number"
        code, out, _ = run(b"\xef\xbb\xbf" + to_csv(table, header))
        self.assertEqual(code, 0)
        self.assertEqual(findings(out), [])

    def test_names_never_printed(self) -> None:
        private_value = "Zed Q. Nobody 123 Imaginary St"
        header = ["property_name", "address"] + list(FIELDS) + ["location"]
        table = rows({1: {"site_eui_kbtu_sq_ft": "60.0", "ghg_intensity_kg_co2e_sq_ft": "4.8"},
                      2: {"row_id": private_value}, 3: {"latitude": private_value}, 4: {"reporting_status": private_value}})
        for r in table:
            r["property_name"] = private_value
            r["address"] = private_value
            r["location"] = private_value
        for extra in ([], ["--json"]):
            code, out, err = run(to_csv(table, header), extra=extra)
            self.assertEqual(code, 1)
            for part in ("Zed", "Nobody", "Imaginary"):
                self.assertNotIn(part, out + err)

    def test_json_rows(self) -> None:
        table: List[Dict[str, object]] = [dict(r) for r in rows()]
        for r in table:
            for f in list(r):
                if r[f] == "":
                    del r[f]
            if "exempt_from_chicago_energy_rating" in r:
                r["exempt_from_chicago_energy_rating"] = r["exempt_from_chicago_energy_rating"] == "true"
        table[0]["energy_star_score"] = 75
        table[1]["reporting_status"] = True
        table[2]["latitude"] = None
        code, out, _ = run(json.dumps(table).encode("utf-8"), name="t.json")
        self.assertEqual(code, 1)
        self.assertEqual(findings(out), [
            "2020-900001 layout error: energy_star_score has the wrong JSON type",
            "2021-900002 layout error: reporting_status has the wrong JSON type",
            "2022-900003 values warning: only one of latitude and longitude is present",
        ])
        self.assertEqual(infos(out)[-1], "values info: exempt_from_chicago_energy_rating is empty on 1 rows; "
                                         "by data_year: 2019=1")
        long_number = b'[{"data_year": "2020", "id": "1", "row_id": "2020-1", "latitude": ' + b"9" * 5000 + b"}]"
        code, out, _ = run(long_number, name="t.json")
        self.assertEqual(code, 1)
        self.assertIn("2020-1 layout error: latitude has the wrong JSON type", findings(out))

    def test_csv_and_json_agree(self) -> None:
        table = rows({1: {"site_eui_kbtu_sq_ft": "60.0", "ghg_intensity_kg_co2e_sq_ft": "4.8"},
                      2: {"source_eui_kbtu_sq_ft": "1"}, 3: {"row_id": "2022-900002"},
                      4: {"exempt_from_chicago_energy_rating": ""}, 5: {"site_eui_kbtu_sq_ft": "1"},
                      6: {"district_chilled_water_use_kbtu": "-1"}})
        data = to_csv(table)
        lines = data.split(b"\n")
        csv_code, csv_out, _ = run(b"\n".join(lines[:3] + [b""] + lines[3:]) + b"\n")
        objs: List[Dict[str, object]] = [{k: v for k, v in r.items() if v != ""} for r in table]
        for obj in objs:
            if "exempt_from_chicago_energy_rating" in obj:
                obj["exempt_from_chicago_energy_rating"] = obj["exempt_from_chicago_energy_rating"] == "true"
        json_code, json_out, _ = run(json.dumps(objs).encode("utf-8"), name="t.json")
        self.assertEqual((csv_code, json_code), (1, 1))
        self.assertEqual(csv_out.replace("t.csv ", "t.json "), json_out)
        self.assertEqual(len(findings(csv_out)), 8)

    def test_json_input_errors(self) -> None:
        cases = [
            (b"[{", "the file is not valid JSON"),
            (b"[" * 100000, "the file is not valid JSON"),
            (b'{"id": "1"}', "the top level is not a list"),
            (b'[{"id": "1"}, 3]', "item 2 is not an object"),
        ]
        for data, reason in cases:
            with self.subTest(reason=reason):
                code, out, err = run(data, name="t.json")
                self.assertEqual((code, out, err), (2, "", "t.json: input error: %s\n" % reason))


class CliTests(unittest.TestCase):
    def test_usage_errors(self) -> None:
        cases = [
            ([], "exactly one FILE is required"),
            (["a.csv", "b.csv"], "exactly one FILE is required"),
            (["--json", "--json", "a.csv"], "--json given twice"),
            (["-x", "a.csv"], 'unexpected option "-x"'),
            (["a.txt"], "FILE must end in .csv or .json"),
        ]
        for argv, problem in cases:
            with self.subTest(argv=argv):
                out, err = io.StringIO(), io.StringIO()
                self.assertEqual(main(argv, out, err), 2)
                self.assertEqual((out.getvalue(), err.getvalue()), ("", "error: %s\n%s\n" % (problem, USAGE)))

    def test_unreadable_file(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        code = main(["no-such-dir/none.csv"], out, err)
        self.assertEqual((code, out.getvalue()), (2, ""))
        self.assertEqual(err.getvalue(), "no-such-dir/none.csv: input error: cannot read the file\n")

    def test_json_output(self) -> None:
        code, out, err = run(to_csv(rows({2: {"id": "x"}})), extra=["--json"])
        self.assertEqual((code, err), (1, ""))
        obj = json.loads(out)
        self.assertEqual(sorted(obj), ["counts", "errors", "file", "findings", "infos", "input_error",
                                       "not_checked", "warnings"])
        self.assertEqual(obj["findings"][0], {
            "row": "2021-900002", "check": "layout", "severity": "error", "message": "id is not 1 to 12 digits"})
        self.assertEqual((obj["file"], obj["input_error"], obj["errors"], obj["warnings"], obj["infos"]),
                         ("t.csv", None, 1, 0, 5))
        self.assertEqual(obj["counts"], {"area-fit": 1, "ghg-intensity": 1, "layout": 2, "site-eui": 1, "values": 1})
        self.assertEqual(obj["not_checked"], FOOTER)
        code, out, err = run(b"", extra=["--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["input_error"], "t.csv: input error: the file is empty")
        self.assertEqual(json.loads(out)["findings"], [])


if __name__ == "__main__":
    unittest.main()
