# Vehicle emissions and ownership-cost workbench

[中文说明](README.md) · [English field reference](docs/data-schema.en.md)

An offline, bilingual workbench for comparing ICE, BEV, HEV, and PHEV vehicles under explicit operating and transport-service assumptions. China and United States are separate markets; interface language does not select or convert the market. Python 3.11+, no runtime dependencies, no CDN, no telemetry.

![US EPA-based operating scenarios with explicit synthetic CO2e factors](examples/us-comparison.svg)

## Run in English for the United States

From the downloaded source directory:

```bash
python -m china_vehicle_benchmark serve --lang en --market US
```

Open `http://127.0.0.1:8765/?lang=en&market=US`. The service binds only to `127.0.0.1`. The Language and Market selectors are independent. Chinese/China remains the default; `?lang=en&market=CN` gives an English interface for Chinese data.

Optional installation:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install .
china-vehicle-benchmark serve --lang en --market US
```

Building needs setuptools. Running from source, viewing examples, and executing the standard-library tests work offline.

## Full lifecycle mode (0.3)

Choose **Full lifecycle** alongside the existing operating view. The dashboard exposes lifespan, materials, assembly, initial battery, distribution, full fuel cycle, maintenance, replacement events, end-of-life treatment and recycling credit, with editable inventories and explicit source coverage. It also reports lifetime distance/service intensities and replacement-aware TCO.

Every added bundled lifecycle number is a **synthetic scenario assumption**, including the EPA and Audi configurations. These are not official vehicle LCAs, ISO verifications, or GREET results. Unknown inventory entries produce a null total and exact gaps, never assumed zeros. Complete means complete only under the declared boundary; exclusions remain visible.

```bash
python -m china_vehicle_benchmark compare --analysis-basis lifecycle --lang en --market US --scenario epa-47343-operation --scenario epa-47909-operation --scenario epa-47243-operation --scenario epa-47500-operation --out results/lifecycle
python -m china_vehicle_benchmark crossover --analysis-basis lifecycle --lang en --market US --scenario epa-47500-operation --energy electricity --reduction 1 --vehicle-count 10 --out results/lifecycle/phev-crossover.json
```

Default demo lifespan is an editable 15 years. Annual mode/route sequences repeat across the lifespan; replacement events stay at their declared distances, and end-of-life applies only at the exact endpoint. Full paired export keeps the matching lifetime evaluation period. See the [inventory contract](docs/lifecycle-data-schema.en.md), [methodology and exclusions](docs/lifecycle-methodology.en.md), and [three-tool lifecycle pipeline](examples/lifecycle-pipeline/README.md) ([portable runner](examples/lifecycle-pipeline/run_pipeline.py)).

## US data actually included

The US sample contains **36 configurations and 36 scenarios**: **32 hypothetical configurations** across sedan, SUV, MPV, light truck, medium truck, heavy rigid truck, semitrailer tractor, and commercial bus, each with ICE/BEV/HEV/PHEV variants; plus **four MY2024 passenger-car records** from US EPA/DOE FuelEconomy.gov:

| Powertrain | Configuration and official record | Source-native fact used |
| --- | --- | --- |
| ICE | [Toyota Corolla, 47343](https://www.fueleconomy.gov/ws/rest/vehicle/47343) | 35 US mpg combined; 2.0 L, FWD, Automatic (AV-S10); EPA Compact Cars |
| HEV | [Toyota Prius, 47243](https://www.fueleconomy.gov/ws/rest/vehicle/47243) | 57 US mpg combined; FWD, variable-ratio automatic; EPA Midsize Cars |
| BEV | [Tesla Model 3 RWD, 47909](https://www.fueleconomy.gov/ws/rest/vehicle/47909) | `combE=25.4472` kWh/100 mi; `comb08=132` is **MPGe**, not gasoline mpg |
| PHEV | [Toyota Prius Prime, 47500](https://www.fueleconomy.gov/ws/rest/vehicle/47500) | Charge-sustaining: 48 US mpg. Charge-depleting: 29 kWh/100 mi and 0 USgal/100 mi. EPA utility factor .677, range 40 mi, and 79 MPGe retained as distinct source fields |

Official definitions: [FuelEconomy.gov web services](https://fueleconomy.gov/feg/ws/index.shtml). Source records were checked on 2026-12-01. The PHEV example assumes **50% charge-depleting distance plus 50% charge-sustaining distance**, explicitly represented as two stages. It does not add both full-mode energy rates, treat MPGe as mpg, or substitute EPA's utility factor for the user-assumed 50/50 mix. Its blended operating energy is labeled **user input**, while the source-native mode facts remain public nominal observations.

Annual distance 12,000 mi, 1.5 occupants, USD 3.50/USgal, and USD 0.16/kWh are assumptions. Harmonized demonstration factors are gasoline 3 kg CO2e/L, diesel 3.3 kg CO2e/L, electricity 0.4 kg CO2e/kWh, all **synthetic well-to-wheel assumptions**. These are not EPA tailpipe CO2 values or certified lifecycle factors. Purchase, maintenance, and residual costs for the real configurations are unavailable, so their TCO is unavailable. Synthetic commercial variants are hypothetical, not a list of vehicles on sale. US classification retains EPA VClass when available; it does not apply Chinese GB/GA standards to US vehicles or claim unverified FMVSS/GVWR classes.

Chinese data remains separate: 34 configurations / 35 scenarios, including 32 synthetic configurations and two sourced Audi A3 WLTC configurations. No implicit currency conversion or national-fleet extrapolation occurs.

## Native US presentation, canonical SI exchange

The US interface accepts USD/USgal fuel prices, miles/year, and actual loaded payload in **US short tons**. It displays USgal/100 mi, mpg, kWh/100 mi, g CO2e/mile, passenger-miles, and short-ton-miles. Physical calculations and cross-project JSON remain in km, L, kg, and **metric tonnes**. Changing interface language does not change any physical result, price, or currency.

Exact constants: 1 mi = 1.609344 km; 1 USgal = 3.785411784 L; 1 US short ton = 0.90718474 metric tonnes. Metric tonne and short ton are different quantities. All emissions reported as `t CO2e` use metric tonnes.

Costs use generic JSON keys `annual_energy_cost`, `cost_per_vehicle_km`, `cost_per_transport_unit`, and `tco`, with explicit `currency` and `currency_year`. Legacy `*_cny` aliases appear only for CNY rows; USD is never stored under a CNY-named key. CSV includes effective stage prices, factors, costs, sources, and an explicitly named `display_json` for the selected presentation units.

Equal-service reductions use the first selected reference only within matching market, currency/currency year, region/year, test cycle, boundary, and passenger/freight groups. The supplied PHEV mixture shares the EPA combined nominal test-cycle group, while its user-assumed mode share is separately disclosed. Different test cycles remain separate. Gasoline-only mpg on a PHEV row excludes its additional electricity use and is explicitly labeled. A changed load affects the service denominator; change stage energy separately if modeling how payload changes consumption.

## CLI examples and verification

```bash
python -m china_vehicle_benchmark compare --lang en --market US --scenario epa-47343-operation --scenario epa-47243-operation --scenario epa-47909-operation --scenario epa-47500-operation --out results/us
python -m china_vehicle_benchmark crossover --lang en --market US --scenario epa-47343-operation --energy gasoline --reduction 1 --vehicle-count 10 --evaluation-years 5 --out results/us/crossover.json
python -m china_vehicle_benchmark crossover --lang en --market US --scenario epa-47500-operation --energy electricity --reduction 1 --out results/us/phev-counterfactual.json
python -m china_vehicle_benchmark validate examples/us-dataset.json --lang en --market US
python -m unittest discover -s tests -v
```

CLI `--reduction` always uses canonical energy units per 100 km; the dashboard's visible reduction field uses its displayed native unit and converts it before exporting. For mode-specific PHEV stages, the chosen energy improvement is applied proportionally across stages, leaving zero-energy modes at zero and preserving other energy inputs. Manufacturing assumptions (6000 kg baseline, 600 kg additional by default) are editable synthetic values for every powertrain, not observed manufacturing emissions.

See [the portable English/US three-tool pipeline](examples/pipeline-us/README.md). Rebuild US demo data with `python examples/generate_us.py`; [verify official reference facts](scripts/verify_us_reference.py) when online. Normal execution never downloads source data.

## Import your own data

Copy `examples/us-dataset.json`, preserve the separate configuration/scenario/source tables, and validate before using “Import local JSON” or `serve --data your-file.json --lang en --market US`. Import data is sent only to the loopback server. Select the matching market before importing: USD and CNY are not interchangeable labels. Missing prices suppress cost metrics only; missing payload/occupancy suppresses corresponding service metrics only. Unknown costs are null, never filled with zero.

Undiscounted TCO = purchase + study years × (annual energy + annual maintenance) − residual value, all in the same currency year. Manufacturing, infrastructure, financing, taxes, subsidies, discounting, future energy prices, and vehicle replacement are outside the default operating model.

## Licensing

Code: [MIT](LICENSE). Original synthetic datasets: CC0-1.0. Official factual vehicle extracts retain agency/manufacturer attribution and their stated reuse conditions in `sources[].reuse`; third-party documents and logos are not relicensed under MIT or redistributed here.
