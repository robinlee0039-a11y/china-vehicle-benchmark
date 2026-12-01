# Lifecycle carbon: scope and accounting choices

[中文](lifecycle-methodology.md)

This workbench performs a **parameterized greenhouse-gas inventory** over a declared vehicle life. Its functional unit is one vehicle providing its stated lifetime distance and transport service. Per-mile, per-kilometre, passenger-service and freight-service results use the same cumulative inventory and explicit service denominators.

The US Department of Energy distinguishes the fuel cycle (energy production, distribution and use) from the vehicle cycle (materials, vehicle/battery production and end of life). A cradle-to-grave comparison combines both. See [DOE Alternative Fuels Data Center](https://afdc.energy.gov/vehicles/electric-emissions). DOE's [R&D GREET overview](https://www.energy.gov/cmei/rd-greet-life-cycle-assessment-model) also discusses production facilities and the role of a common functional unit. These sources explain the boundary; they are not numerical sources for the bundled illustrative inventories.

## What is counted

The declared inventory separates vehicle materials, vehicle assembly, initial battery, delivery, lifetime energy, maintenance, discrete replacement events, final processing, and recycling credit. Initial production is counted once. Component replacement entries must include any production and disposal burdens assigned to that replacement; their final treatment must not also be counted in the vehicle's final-disposal entry.

An aggregate well-to-wheel energy factor is used once. In split accounting, vehicle-operation and upstream factors are added in the same energy unit. Supplying a separate upstream factor alongside a bundled well-to-wheel factor is an overlap error. Electricity's zero tailpipe emissions do not imply zero electricity-production emissions.

Every phase value carries its own data kind, source, year and region. Real EPA/Audi configurations still have only the factual specification coverage documented for those records. Their illustrative lifecycle inventories are separate scenario assumptions. Unknown lifecycle data remains missing; a known subtotal does not become a complete footprint by treating omitted phases as zero.

## Timing, scope and comparison

Production and delivery occur at the beginning. Energy and maintenance accumulate with actual distance. Replacement burdens occur at their declared distance. Final processing and recycling credit occur only when the declared service life is reached. A shortened observation horizon excludes future events and cannot be exported as a completed cradle-to-grave investment.

Replacement jumps can reverse which vehicle has lower cumulative emissions without the curves becoming exactly equal. A jump crossing and an exact equality point are different outputs. Financial costs are reported separately; carbon emissions are not financially discounted.

The cutoff recycling method uses no avoided-production credit. An avoided-burden scenario subtracts the separately documented recycling credit once. Compare vehicles using the same method, boundary, characterization basis and functional service. A monetary residual value is not a carbon credit. Road or charging-facility construction, when excluded, appears explicitly in the declared exclusions. Fuel-production infrastructure must either be represented in the supplied factors/inventory or listed as an exclusion; it is not inferred from energy consumption alone.

## Interpreting the result

“Complete” describes the supplied inventory **under its declared boundary and listed exclusions**. It is not a certification or an ISO-conformity determination. This tool does not execute GREET, license a proprietary inventory database, or infer full real-world footprints from fuel-economy labels. It currently characterizes greenhouse-gas emissions; other LCA impact categories, such as water use or toxicity, are outside this model.

Supplied kg CO2e factors must use a consistent characterization basis (for example, one documented GWP100 method). The application does not convert between characterization methods. Lifespan, future energy factors, replacement timing, prices and recycling allocation are explicit assumptions: scenario comparisons should vary these inputs before drawing a research conclusion. The bundled lifecycle numbers are synthetic examples for verifying the arithmetic and data flow.
