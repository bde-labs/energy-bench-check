# energy-bench-check

Check saved Chicago energy benchmarking data for structural and arithmetic errors.

[![Checks](https://github.com/bde-labs/energy-bench-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/energy-bench-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/energy-bench-check energy-bench-check samples/empty.json
pipx install git+https://github.com/bde-labs/energy-bench-check
energy-bench-check samples/empty.json
python3 -B -m energy_bench_check samples/empty.json
```

For the included empty sample, the output includes:

```text
result errors=0 warnings=0 infos=5
```

The sample and module command require a local checkout.


An offline checker for a saved copy of the City of Chicago "Chicago Energy Benchmarking" table (dataset `xq83-jr8c` on the City of Chicago Data Portal: one row per large building per data year). It tests whether the file is intact and whether its published intensities agree with the city's own column definitions: site energy use intensity (EUI) is site energy divided by gross floor area, and greenhouse gas (GHG) intensity is total emissions divided by gross floor area.

This is an engineering demo. It checks that a saved table is intact and that its arithmetic and its columns agree with each other. It does not judge whether any building's energy use is right, and it cannot tell why a floor area does not fit. The table is the city's, and it may change at any time.

It reads only the file you name, writes nothing, and never uses the network. Python 3.9 or later, standard library only.

## Data disclaimer

This site provides applications using data that has been modified for use from its original source, www.cityofchicago.org, the official website of the City of Chicago. The City of Chicago makes no claims as to the content, accuracy, timeliness, or completeness of any of the data provided at this site. The data provided at this site is subject to change at any time. It is understood that the data provided at this site is being used at one's own risk.

## Input

A `.csv` file in the form the portal's API writes (`.../resource/xq83-jr8c.csv`: one header row of lowercase field names such as `site_eui_kbtu_sq_ft`; blank lines between data rows are skipped), or a `.json` file holding the API's JSON array of row objects (a field with no value is left out of an object or is `null`, and `exempt_from_chicago_energy_rating` may be JSON `true` or `false`). The tool reads 20 fields and ignores every other column. It never reads or prints building names, addresses or locations, and it prints no coordinate.

## Run

```
python3 -B -m energy_bench_check [--json] FILE.csv|FILE.json
```

Each finding is one line: `<file> <row> <check> <severity>: <message>`. The row is the `row_id` value, `row<N>` when that value is not of the form `YYYY-<digits>`, or `-` for a line about the whole file. After the findings come a `result` line, a `counts` line (lines per check, info lines included) and a `not checked:` line. `--json` prints one JSON object instead.

Exit codes: 0 when there is no error, 1 when there is at least one error, 2 for a usage problem or a file that cannot be read as a benchmarking table.

## What it checks

Numbers are read as exact decimals. An empty value means "not stated", never 0.

- `layout` (error): `data_year` is four digits, `id` is 1 to 12 digits, `row_id` equals `<data_year>-<id>` and never repeats, `reporting_status` is one of `Submitted`, `Submitted Data`, `Not Submitted`, `Exempt` and `Not Covered 2024`, the exempt flag is empty, `true` or `false`, and every number field is empty or a plain decimal. A field that fails is skipped by every later test of that row, and a row whose `data_year` fails is counted under `?` in the per-year counts. An `info` line gives the rows per data year and per status, and another notes when `Submitted Data` appears.
- `site-eui` (warning): the stated site EUI differs from (electricity + natural gas + district steam + district chilled water + other fuel) divided by the floor area by more than half a unit of the last digit printed in the stated value (0.05 for `35.0`, 0.5 for `35`). Tested when the floor area is above 0, the EUI is stated and at least one fuel is stated. The message names the stated value, the computed value and the ratio stated / computed.
- `ghg-intensity` (warning): the same rule for the stated GHG intensity against total emissions times 1,000 divided by the floor area. An `info` line for each of the two checks counts the rows tested, the rows that differ, and the rows whose ratio is more than 5% from 1, per data year.
- `area-fit` (warning): both intensities are more than 5% from what the published floor area gives, and the two ratios are within 0.02 of each other. The message names the floor area both intensities fit (fuel sum / site EUI) and the two ratios, and says the tool cannot tell which column is wrong. Tested when the floor area, site EUI, GHG intensity, total emissions and fuel sum are all above 0. An `info` line counts these rows per data year.
- `values` (warning): a `Not Submitted` or `Exempt` row with any of the ten value fields (five fuels, site and source EUI, total emissions, GHG intensity, ENERGY STAR score) set; a `Submitted` or `Submitted Data` row with none of them set; a negative fuel or floor area; a floor area of 0; source EUI below site EUI by more than 0.05; an ENERGY STAR score that is not a whole number from 1 to 100; a Chicago Energy Rating on a row whose exempt flag is `true`; a latitude and longitude outside the box 41.6 to 42.1 north and -87.95 to -87.5 east, or only one of the two; `year_built` before 1800 or after `data_year`. An `info` line counts the rows whose exempt flag is empty, per data year.

## Not checked

Names, addresses, locations, property types, water use, weather-normalized values, why a floor area does not fit, and whether any building's energy use is right.

## Tests

`bash check` runs the unit tests offline. Every building in the tests is made up and built in memory; no City of Chicago row is included.

## Contributing

Report bugs or propose changes in [issues](https://github.com/bde-labs/energy-bench-check/issues). Discuss ideas in [Discussions](https://github.com/bde-labs/energy-bench-check/discussions). Run `bash check` before submitting changes.
