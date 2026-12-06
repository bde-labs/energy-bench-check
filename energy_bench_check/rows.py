"""The row checks: layout, intensity, area fit and values."""
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from typing import Dict, Optional, Set

from .fields import (
    AREA, DECIMAL_RE, DECIMALS, EXEMPT, FIELDS, FIRST_YEAR, FIVE_PERCENT, FLAGS, FUELS,
    GHG_INTENSITY, ID_RE, LAT_BOX, LON_BOX, NOT_REPORTED, RATING, RATIO_GAP, ROW_ID_RE,
    SCORE, SCORE_RANGE, SITE_EUI, SOURCE_EUI, SOURCE_GAP, STATUSES, SUBMITTED, TOTAL_GHG,
    VALUES, YEAR_RE,
)
from .model import Report

PRECISION = 60


class Tally:
    """Counts for one intensity check: rows tested, rows over the tolerance, rows over 5% per data year."""

    def __init__(self) -> None:
        self.tested = 0
        self.differ = 0
        self.over: Dict[str, int] = {}

    def over_total(self) -> int:
        return sum(self.over.values())


class Checker:
    """Feed rows in file order with check_row, then call finish once."""

    def __init__(self, report: Report) -> None:
        self.report = report
        self.rows = 0
        self.years: Dict[str, int] = {}
        self.statuses: Dict[str, int] = {}
        self.empty_flags: Dict[str, int] = {}
        self.area_fit: Dict[str, int] = {}
        self.site = Tally()
        self.ghg = Tally()
        self.seen: Set[str] = set()

    def check_row(self, number: int, values: Optional[Dict[str, Optional[str]]], problem: str) -> None:
        self.rows += 1
        if values is None:
            self.years["?"] = self.years.get("?", 0) + 1
            self.report.add("row%d" % number, "layout", "error", problem)
            return
        row_id = values["row_id"]
        name = row_id if row_id is not None and ROW_ID_RE.fullmatch(row_id) else "row%d" % number
        good: Dict[str, str] = {}
        for f in FIELDS:
            problem = _layout_problem(f, values[f])
            if problem:
                self.report.add(name, "layout", "error", problem)
            else:
                good[f] = values[f] or ""
        self._keys(name, good)
        year = good.get("data_year", "?")
        self.years[year] = self.years.get(year, 0) + 1
        if "reporting_status" in good:
            status = good["reporting_status"]
            self.statuses[status] = self.statuses.get(status, 0) + 1
        if good.get(EXEMPT) == "":
            self.empty_flags[year] = self.empty_flags.get(year, 0) + 1
        with localcontext() as ctx:
            ctx.prec = PRECISION
            self._intensity(name, year, good)
            self._area_fit(name, year, good)
            self._values(name, good)

    def _keys(self, name: str, good: Dict[str, str]) -> None:
        if "row_id" not in good:
            return
        row_id = good["row_id"]
        if "data_year" in good and "id" in good and row_id != good["data_year"] + "-" + good["id"]:
            self.report.add(name, "layout", "error", "row_id is not <data_year>-<id>")
        if row_id in self.seen:
            self.report.add(name, "layout", "error", "row_id repeats an earlier row")
        else:
            self.seen.add(row_id)

    def _intensity(self, name: str, year: str, good: Dict[str, str]) -> None:
        area = _number(good, AREA)
        if area is None or area <= 0:
            return
        fuels = [good[f] for f in FUELS if good.get(f, "") != ""]
        if any(f not in good for f in FUELS):
            fuels = []
        stated = good.get(SITE_EUI, "")
        if stated != "" and fuels:
            computed = sum((Decimal(v) for v in fuels), Decimal(0)) / area
            self._compare(name, year, "site-eui", self.site, SITE_EUI, stated, computed,
                          "(electricity + natural gas + district steam + district chilled water + other fuel) / floor area")
        total = good.get(TOTAL_GHG, "")
        stated = good.get(GHG_INTENSITY, "")
        if total != "" and stated != "":
            computed = Decimal(total) * 1000 / area
            self._compare(name, year, "ghg-intensity", self.ghg, GHG_INTENSITY, stated, computed,
                          "total emissions * 1000 / floor area")

    def _compare(self, name: str, year: str, check_id: str, tally: Tally, field: str,
                 stated: str, computed: Decimal, formula: str) -> None:
        tally.tested += 1
        value = Decimal(stated)
        places = _places(stated)
        r: Optional[Decimal] = None
        if computed > 0:
            r = value / computed
            if abs(r - 1) > FIVE_PERCENT:
                tally.over[year] = tally.over.get(year, 0) + 1
        if abs(value - computed) <= Decimal(5).scaleb(-(places + 1)):
            return
        tally.differ += 1
        ratio = _fixed(r, 3) if r is not None else "none"
        self.report.add(name, check_id, "warning", "%s is %s but %s = %s (ratio %s)"
                        % (field, stated, formula, _fixed(computed, places + 2), ratio))

    def _area_fit(self, name: str, year: str, good: Dict[str, str]) -> None:
        nums = {f: _number(good, f) for f in (AREA, SITE_EUI, GHG_INTENSITY, TOTAL_GHG)}
        area, eui, ghg, total = nums[AREA], nums[SITE_EUI], nums[GHG_INTENSITY], nums[TOTAL_GHG]
        if any(f not in good for f in FUELS) or all(good[f] == "" for f in FUELS):
            return
        fuel = sum((Decimal(good[f]) for f in FUELS if good[f] != ""), Decimal(0))
        if area is None or eui is None or ghg is None or total is None:
            return
        if area <= 0 or eui <= 0 or ghg <= 0 or total <= 0 or fuel <= 0:
            return
        eui_ratio = eui / (fuel / area)
        ghg_ratio = ghg / (total * 1000 / area)
        if abs(eui_ratio - 1) <= FIVE_PERCENT or abs(ghg_ratio - 1) <= FIVE_PERCENT:
            return
        if abs(eui_ratio - ghg_ratio) > RATIO_GAP:
            return
        self.area_fit[year] = self.area_fit.get(year, 0) + 1
        self.report.add(name, "area-fit", "warning",
                        "both intensities fit a floor area of %s sq ft, not the published %s "
                        "(published / implied %s by site EUI, %s by GHG intensity); "
                        "the tool cannot tell which column is wrong"
                        % (_fixed(fuel / eui, 0), good[AREA], _fixed(eui_ratio, 3), _fixed(ghg_ratio, 3)))

    def _values(self, name: str, good: Dict[str, str]) -> None:
        status = good.get("reporting_status")
        if status is not None and all(f in good for f in VALUES):
            count = sum(1 for f in VALUES if good[f] != "")
            if status in NOT_REPORTED and count:
                self.report.add(name, "values", "warning",
                                "reporting_status is %s but %d value fields are set" % (status, count))
            elif status in SUBMITTED and not count:
                self.report.add(name, "values", "warning",
                                "reporting_status is %s but no value field is set" % status)
        for f in FUELS + (AREA,):
            v = _number(good, f)
            if v is not None and v < 0:
                self.report.add(name, "values", "warning", "%s is negative (%s)" % (f, good[f]))
        area = _number(good, AREA)
        if area is not None and area == 0:
            self.report.add(name, "values", "warning", "%s is 0" % AREA)
        site, source = _number(good, SITE_EUI), _number(good, SOURCE_EUI)
        if site is not None and source is not None and site - source > SOURCE_GAP:
            self.report.add(name, "values", "warning", "%s %s is below %s %s by more than %s"
                            % (SOURCE_EUI, good[SOURCE_EUI], SITE_EUI, good[SITE_EUI], SOURCE_GAP))
        score = _number(good, SCORE)
        if score is not None and not (score == score.to_integral_value() and SCORE_RANGE[0] <= score <= SCORE_RANGE[1]):
            self.report.add(name, "values", "warning", "%s %s is not a whole number from %d to %d"
                            % (SCORE, good[SCORE], SCORE_RANGE[0], SCORE_RANGE[1]))
        if good.get(EXEMPT) == "true" and good.get(RATING, "") != "":
            self.report.add(name, "values", "warning", "%s is set but %s is true" % (RATING, EXEMPT))
        self._place(name, good)
        built = _number(good, "year_built")
        if built is not None:
            if built < FIRST_YEAR:
                self.report.add(name, "values", "warning", "year_built %s is before %d" % (good["year_built"], FIRST_YEAR))
            elif "data_year" in good and built > int(good["data_year"]):
                self.report.add(name, "values", "warning", "year_built %s is after data_year %s"
                                % (good["year_built"], good["data_year"]))

    def _place(self, name: str, good: Dict[str, str]) -> None:
        lat, lon = good.get("latitude"), good.get("longitude")
        if lat is None or lon is None:
            return
        if (lat == "") != (lon == ""):
            self.report.add(name, "values", "warning", "only one of latitude and longitude is present")
        elif lat != "" and not (LAT_BOX[0] <= Decimal(lat) <= LAT_BOX[1] and LON_BOX[0] <= Decimal(lon) <= LON_BOX[1]):
            self.report.add(name, "values", "warning", "latitude or longitude is outside the Chicago box %s to %s, %s to %s"
                            % (LAT_BOX[0], LAT_BOX[1], LON_BOX[0], LON_BOX[1]))

    def finish(self) -> None:
        line = "%d rows; by data_year: %s; by reporting_status: %s" % (
            self.rows, _per(self.years), _per(self.statuses))
        self.report.add("-", "layout", "info", line)
        if self.statuses.get("Submitted Data"):
            self.report.add("-", "layout", "info", "reporting_status 'Submitted Data' appears on %d rows; "
                            "it is treated like 'Submitted'" % self.statuses["Submitted Data"])
        for check_id, tally in (("site-eui", self.site), ("ghg-intensity", self.ghg)):
            self.report.add("-", check_id, "info",
                            "%d of %d tested rows differ by more than half a unit of the last digit; "
                            "%d by more than 5%%; over 5%% by data_year: %s"
                            % (tally.differ, tally.tested, tally.over_total(), _per(tally.over)))
        self.report.add("-", "area-fit", "info", "%d rows; by data_year: %s"
                        % (sum(self.area_fit.values()), _per(self.area_fit)))
        self.report.add("-", "values", "info", "%s is empty on %d rows; by data_year: %s"
                        % (EXEMPT, sum(self.empty_flags.values()), _per(self.empty_flags)))


def _layout_problem(f: str, v: Optional[str]) -> str:
    if v is None:
        return "%s has the wrong JSON type" % f
    if f == "data_year":
        return "" if YEAR_RE.fullmatch(v) else "data_year is not four digits"
    if f == "id":
        return "" if ID_RE.fullmatch(v) else "id is not 1 to 12 digits"
    if f == "row_id":
        return "" if ROW_ID_RE.fullmatch(v) else "row_id is not four digits, a hyphen and 1 to 12 digits"
    if f == "reporting_status":
        return "" if v in STATUSES else "reporting_status is not one of the five known spellings"
    if f == EXEMPT:
        return "" if v in FLAGS else "%s is not empty, true or false" % EXEMPT
    if f in DECIMALS:
        return "" if v == "" or DECIMAL_RE.fullmatch(v) else "%s is not a decimal" % f
    return ""


def _number(good: Dict[str, str], f: str) -> Optional[Decimal]:
    v = good.get(f, "")
    return Decimal(v) if v != "" else None


def _places(v: str) -> int:
    return len(v.split(".", 1)[1]) if "." in v else 0


def _fixed(v: Decimal, places: int) -> str:
    return str(v.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN))


def _per(counts: Dict[str, int]) -> str:
    items = ["%s=%d" % kv for kv in sorted(counts.items())]
    return " ".join(items) if items else "none"
