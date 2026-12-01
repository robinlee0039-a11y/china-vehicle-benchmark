# Field and unit reference, version 0.2

Input `schema_version=1` remains backward compatible. UTF-8 JSON contains `sources`, `vehicles`, and `scenarios` arrays, with unique IDs and explicit source references. Null means unavailable; zero means a known zero. Numeric values must be finite and cannot be booleans. Chinese and English data-provenance enums are accepted; language and market are separate concerns.

## Canonical quantities

| Quantity | Stored unit | US display/input |
| --- | --- | --- |
| Distance, `annual_km`, `stages[].km` | km | mi; multiply by 1.609344 on input |
| Gasoline/diesel consumption | L/100 km | USgal/100 mi; multiply stored value by 1.609344/3.785411784 |
| Electricity consumption | kWh/100 km | kWh/100 mi; multiply by 1.609344 |
| Fuel price | currency/L | USD/USgal divided by 3.785411784 on input |
| Actual loaded `payload_t` | metric tonnes | US short tons × .90718474 on input |
| Vehicle intensity | g CO2e/km | g CO2e/mi = ×1.609344 |
| Freight intensity | g CO2e/metric-tonne-km | g CO2e/US-short-ton-mile = ×.90718474×1.609344 |
| Abatement | metric tonnes CO2e | Always metric tonnes, never short tons |

MPGe is an energy-equivalence rating, not gasoline mpg. Preserve source-native mode fields separately in `vehicles[].source_native`. PHEV charge-depleting and charge-sustaining energy belongs in separate stages with explicit distance shares; never add full-mode rates as if both occurred over all miles.

## Configuration table

`id`, `name`, `original_name`, `model_year` (nullable), `market` (CN/US), `category` (乘用车/passenger or 商用车/commercial), `subtype` (货车/freight or 客车/bus), `body`, `mass_class`, `structure`, `powertrain`, `gross_mass_kg` (maximum allowed gross mass, not actual payload), `classification_standard`, `classification_status`, `test_cycle`, `consumption_basis`, `energy_kind`, `source_ids`.

`energy_per_100km` maps gasoline/diesel/electricity/hydrogen/natural_gas to canonical amounts. `energy_units` maps the same energy to L, kWh, or kg. `consumption_basis` accepts 标称/nominal, 实测/measured, 合成/synthetic. Provenance kind accepts 公开实值/public, 用户输入/user, 合成示例/synthetic. A nominal mode mixture derived using a user distance share is user data, even when its individual mode facts are public.

## Scenario table

`id`, `vehicle_id`, `market`, `region`, `year`, `use`, `annual_km`, `occupancy`, `payload_t`, `empty_ratio` (0–1), `currency` (CNY/USD), `currency_year`, `evaluation_years`, `energy_kind`, `price_kind`, `factor_kind`, `boundary`, `source_ids`, `assumption_note`. US scenarios require USD; CN scenarios require CNY. Cost inputs are `{purchase,maintenance_per_year,residual}` in that scenario's currency and price year. All three may be null.

`stages` is a nonempty array containing `name`, `km`, optional `energy_per_100km`, `factors`, and `prices`. Stage distances sum to annual distance. Every nonzero energy needs a factor `{value,unit,source_id}` with `kg CO2e/L`, `kg CO2e/kWh`, or `kg CO2e/kg`. Factors retain their source's year and geography in crossover exports. Boundary harmonization is a modeling responsibility; the supplied US examples use one explicitly synthetic WTW CO2e boundary rather than mixing EPA tailpipe CO2 with grid CO2e.

Passenger service = annual km × actual average occupants. Freight service = annual km × (1 − empty ratio) × actual loaded metric tonnes; emissions include empty miles. Equal-service reductions never cross market, currency year, region/year, test cycle, boundary, or passenger/freight groups.

## Sources

Each source requires `id`, `institution`, `url`, `locator`, `year`, `region`, `unit`, `boundary`, and `reuse`. A source locator identifies the original record, field, table, row, or column. Synthetic sources use `about:blank` plus a reproducible local generator locator. Keep public nominal facts, user assumptions, and synthetic factors distinguishable; a source URL does not make an assumed operation real.

## Results and API

Canonical result fields include `annual_emissions_kg`, `g_per_vehicle_km`, `transport_work`, `transport_unit`, `g_per_transport_unit`, generic `annual_energy_cost`, `cost_per_vehicle_km`, `cost_per_transport_unit`, `tco`, `currency`, and `currency_year`. CNY-only compatibility aliases are `annual_energy_cost_cny`, `cny_per_vehicle_km`, `cny_per_transport_unit`, `tco_cny`. They are absent from USD rows and USD CSV headers.

`display` explicitly labels native distance, energy, payload, and service units without replacing canonical values. `nominal_energy_per_100km` and `measured_energy_per_100km` remain separate; the effective weighted operating value is `energy_per_100km`. CSV retains sources, stage assumptions, and costs in `sources_json`, `stages_json`, and `cost_json`; `display_json` preserves selected presentation units.

`POST /api/calculate` accepts `{dataset,scenario_ids,overrides,lang,units,display_inputs}`. With `display_inputs=true, units='us'`, override `annual_distance` is miles, `payload` is US short tons, and gasoline/diesel prices are USD/USgal. Otherwise inputs are canonical. `GET /api/demo?market=US` returns bundled US data. `POST /api/validate` validates local data. All APIs require loopback Host/Origin and JSON POST bodies.

`POST /api/crossover` and the crossover CLI export canonical SI exchange JSON: scenario ID, currency/year, vehicle count, study years, baseline/improved manufacturing kg and energy/100 km, and stage distance km with complete factor source metadata. Variable-energy stages include `baseline_energy_per_100km` / `improved_energy_per_100km`; reducing one energy proportionally preserves PHEV mode zeros and leaves other energies unchanged. Fleet export uses metric tonnes after multiplying per-vehicle kg by vehicle count and dividing by 1000.
