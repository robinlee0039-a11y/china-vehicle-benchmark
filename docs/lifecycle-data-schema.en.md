# Lifecycle accounting and inventory exchange (0.3)

Lifecycle mode is a parameterized greenhouse-gas inventory calculator. It is not an ISO certification, an independent verification, or a GREET run. See [methodological scope and official references](lifecycle-methodology.en.md).

## Select the accounting basis

The dashboard has separate **Operating phase** and **Full lifecycle** views. Existing operating results keep their previous meaning. Lifecycle mode adds raw-material extraction/processing, vehicle assembly, the initial battery, delivery, the full energy/fuel cycle, maintenance, explicit replacements, end-of-life treatment, and an explicitly sourced recycling credit.

```bash
python -m china_vehicle_benchmark compare --analysis-basis lifecycle --lang en --market US --scenario epa-47343-operation --scenario epa-47909-operation --scenario epa-47243-operation --scenario epa-47500-operation --out results/lifecycle
python -m china_vehicle_benchmark crossover --analysis-basis lifecycle --lang en --market US --scenario epa-47500-operation --energy electricity --reduction 1 --vehicle-count 10 --out results/lifecycle/phev-crossover.json
```

Optional `--lifetime-years` and `--lifetime-km` override the inventory. CLI distance and reduction inputs remain canonical km and energy units/100 km. The US dashboard displays and converts miles, USgal, and actual payload short tons before calculation. Default example lifetimes are 15 years; their lifetime distance is annual distance × 15.

## Inventory attached to a scenario

Each scenario can contain an optional `lifecycle` object. Missing required entries produce a null lifecycle total, an exact missing-field list, and a clearly labeled known subtotal. A missing phase is never assumed to be zero. An explicit zero requires the same source metadata as any other number.

Each emissions entry has `{value,source,kind,year,region}`. Value is nonnegative finite; source/region are nonempty strings; kind is synthetic/user/public; year is an integer. No undisclosed default emission factor is substituted.

| Field | Meaning and unit |
| --- | --- |
| schema_version | Integer 1 |
| boundary_id | Shared declared cradle-to-grave boundary identifier |
| lifetime_km, lifetime_years | Declared full lifetime, canonical km and years |
| energy_factor_scope | well_to_wheel or split |
| production.materials_kg | Extraction and materials processing, kg CO2e/vehicle |
| production.assembly_kg | Vehicle fabrication/assembly excluding separately listed battery |
| production.battery_kg | Initial battery; not replacement batteries |
| distribution_kg | Delivery emissions incurred at distance zero |
| maintenance_kg_per_km | Continuous maintenance emissions per vehicle-km |
| replacement_events | Explicit positive-distance events, described below |
| end_of_life.processing_kg | Final treatment emissions, only at the lifetime endpoint |
| end_of_life.recycling_credit_kg | Positive credit magnitude, subtracted once at the endpoint |
| end_of_life.allocation_method | cutoff requires an explicitly sourced zero credit; avoided_burden permits an explicit credit |
| excluded_processes | Explicit exclusions; the comparison requires matching normalized sets |
| maintenance_cost_includes_replacements | Boolean financial inclusion flag; required for lifecycle crossover export |

Production components are added once. Lifecycle crossover export sets `manufacturing_kg` equal to their sum; it does not add the same production inventory again. A counterfactual manufacturing delta also changes its production inventory so that the scalar and component sum stay equal.

The synthetic demonstrations use different initial-battery and replacement assumptions for ICE/BEV/HEV/PHEV. Commercial variants use explicitly hypothetical scaled inventories. These figures are not official lifecycle measurements for EPA/Audi configurations and are not manufacturer claims. The initial-battery entry includes a small assumed starter battery for ICE examples. The scenario inventory's `factor_assumption_note` explicitly states that demonstration energy factors are interpreted as synthetic bundled WTW factors for lifecycle mode, not verified full fuel-cycle observations.

## Fuel-cycle overlap rules

In `well_to_wheel`, each stage's existing factor `value` already includes upstream energy plus vehicle operation. It is used once. Supplying `upstream_value`, even zero, is rejected as conflicting accounting.

In `split`, `value` describes vehicle operation only. Each nonzero energy must have a nonnegative `upstream_value` in the same denominator unit and a nonempty `upstream_source`. Total energy emissions use their sum; operation and upstream are also reported as separate details. Never sum the detail columns with `energy_total` again. Source years, regions, kinds and factor scope remain visible.

The dashboard's optional `lifecycle.energy_factors` object can override factors by original stage index and energy, for example `{"0":{"gasoline":{"value":2,"upstream_value":1,"upstream_source":"Study X"}}}`. This preserves imported stage data for operating mode. Editor changes are marked user input; preserve full metadata when importing published factors. USgal-based factor edits are converted to kg CO2e/L internally.

## Event timing and annual profiles

Replacement events are `{id, distance_km, category, emissions_kg:ENTRY, cost}`. IDs are unique and distances strictly positive. An event applies at its distance, before the right-continuous cumulative value. Its emissions include both making the new component and disposing of the replaced component; do not add the replaced component's disposal again at final end-of-life.

Changing lifetime or annual distance does not move event distances. Events outside the new lifetime are explicitly reported as not reached. Export filters these events and preserves an omitted-events provenance record. End-of-life processing and credit occur only at the exact declared lifetime endpoint, never at a slightly shorter observation horizon.

Annual route/mode stages repeat in their declared sequence across the lifetime, including a final partial cycle when necessary. They are not stretched into multi-year PHEV charge-depleting and charge-sustaining blocks. The supplied PHEV retains its assumed 50/50 CD/CS distance shares in the repeated profile. Future factors remain the explicit supplied assumptions; the calculator does not invent future grid decarbonization.

## Costs, coverage and comparisons

Lifecycle TCO = purchase + full-lifetime energy costs + annual maintenance × lifetime years − residual value + incurred replacement costs, unless the inclusion flag says replacements are already included in annual maintenance. Missing incurred replacement costs make TCO unavailable, not zero. Missing financial inputs do not erase otherwise complete emissions inventory results. Carbon recycling credits and monetary residual values are different concepts. Carbon is not financially discounted.

Full-lifetime intensity is total lifecycle kg × 1000 divided by lifetime km, passenger-km or metric-tonne-km. US presentation converts the denominator to miles, passenger-miles or short-ton-miles. Equal-service lifecycle reductions require matching market, currency year, year/region/test cycle, boundary ID, allocation method, energy scope, exclusion set and lifetime years. They normalize to the reference vehicle's full-lifetime service quantity. Incomplete results have no lifecycle reduction.

`coverage=complete` means complete only within the declared scope. `incomplete` lists missing inventory fields. `observation_period` is a shorter-than-lifetime analysis and cannot be exported as a complete cradle-to-grave fleet measure. A known subtotal is not a substitute for a total.

## API and reports

`POST /api/calculate` adds `analysis_basis:'lifecycle'` to the existing API. Overrides are keyed by scenario ID and can contain `lifetime_years`, `lifetime_km`, or a full edited `lifecycle` object. With native US display inputs, `lifetime_distance` is miles. `POST /api/crossover` uses the same analysis basis and one scenario's `overrides` object.

Each result row includes `lifecycle`, `lifecycle_total_kg`, `lifecycle_g_per_vehicle_km`, `lifecycle_g_per_transport_unit`, `lifecycle_tco`, and lifecycle equal-service reference/reduction fields. `lifecycle.lifecycle_breakdown_kg` contains materials, assembly, initial_battery, distribution, energy_total, energy_operation, energy_upstream, maintenance, replacements, end_of_life_processing, signed recycling_credit and total. In bundled WTW, detail operation/upstream fields are null because the supplied factor does not disaggregate them; this is not an inventory gap.

CSV adds explicit lifecycle fields and `lifecycle_json` with inventory, source coverage, factor details, costs, exclusions and timing metadata. Existing operating columns remain labeled operating quantities. Full paired crossover export carries both inventories, compatible manufacturing scalars, repeated full-lifetime stages, source provenance, vehicle count, currency/year and the matching lifetime evaluation period. The independent crossover tool then exports scope-tagged whole-fleet metric-tonne measures for budget optimization.
