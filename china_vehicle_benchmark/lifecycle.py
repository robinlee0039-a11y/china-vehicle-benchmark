"""Explicit cradle-to-grave inventory accounting; unknown quantities stay unknown.

This is a transparent scenario calculator, not an ISO verification or GREET run.
Carbon is never financially discounted. Bundled WTW and split energy factors are
mutually exclusive so the upstream fuel cycle cannot be counted twice.
"""
from __future__ import annotations

import copy
import math

from .model import calculate, compare, number
from .units import KM_PER_MILE, TONNES_PER_SHORT_TON

COMPONENTS = ("materials", "assembly", "initial_battery", "distribution", "energy_total", "maintenance", "replacements", "end_of_life_processing", "recycling_credit")


def resolve_factor_override(base, override, path, sources, scenario):
    factor = copy.deepcopy(base)
    if override is None:
        return factor
    if not isinstance(override, dict):
        raise ValueError(path + ": expected an object")
    override = copy.deepcopy(override)
    changed_value = "value" in override
    explicit = all(key in override for key in ("source", "kind", "year", "region"))
    if explicit:
        if any(not isinstance(override[key], str) or not override[key].strip() for key in ("source", "region")) or override["kind"] not in ("synthetic", "user", "public") or type(override["year"]) is not int or not 1900 <= override["year"] <= 2200:
            raise ValueError(path + ": source/kind/year/region metadata is invalid")
    source_id = override.get("source_id")
    if source_id is not None and source_id not in sources:
        if not explicit:
            raise ValueError(path + ".source_id: unknown source; provide a known source ID or complete source/kind/year/region")
        override.pop("source_id", None)
    if changed_value and not explicit:
        if source_id not in sources:
            raise ValueError(path + ": changed factor value requires complete source/kind/year/region or a known source_id")
        source = sources[source_id]
        override.update(source="User-entered factor citing " + source["institution"] + ": " + source["locator"] + " (" + source["url"] + ")", kind="user",
                        year=source["year"] if type(source["year"]) is int else int(scenario["year"]), region=source["region"])
    if explicit and source_id not in sources:
        factor.pop("source_id", None)
    factor.update(override)
    return factor


def repeated_stage_profile(scenario, lifetime_km, annual_km=None):
    """Repeat the declared annual mode/route sequence, never stretch mode blocks."""
    cycle_km = annual_km if annual_km is not None else scenario["annual_km"]
    remaining, profile = lifetime_km, []
    while remaining > max(1e-9, lifetime_km * 1e-14):
        for index, original in enumerate(scenario["stages"]):
            distance = min(remaining, original["km"] / scenario["annual_km"] * cycle_km)
            if distance <= 0:
                break
            profile.append((index, original, distance))
            remaining -= distance
            if len(profile) > 10000:
                raise ValueError("lifecycle: repeated annual profile exceeds 10000 segments; use a coarser explicit profile")
    return profile


def calculate_lifecycle(vehicle, scenario, overrides=None, *, horizon_km=None, sources=None):
    o = overrides or {}
    inventory = copy.deepcopy(o.get("lifecycle", scenario.get("lifecycle")))
    if inventory is None:
        return {"coverage": "incomplete", "inventory_complete": False, "missing": ["lifecycle"], "total_kg": None,
                "known_subtotal_kg": None, "lifecycle_breakdown_kg": {key: None for key in COMPONENTS + ("energy_operation", "energy_upstream", "total")},
                "tco": None, "inventory": None, "source_coverage": [], "boundary_id": None, "allocation_method": None,
                "energy_factor_scope": None, "lifetime_km": None, "lifetime_years": None, "excluded_processes": []}
    if not isinstance(inventory, dict):
        raise ValueError("lifecycle: expected an object or null")
    if "lifetime_mi" in inventory:
        raise ValueError("lifecycle.lifetime_mi: lifecycle inventory distances must use canonical lifetime_km only")
    source_lookup = {source["id"]: source for source in sources} if isinstance(sources, list) else sources or {}
    gaps, coverage = [], []
    def text(value, path):
        if not isinstance(value, str) or not value.strip():
            gaps.append(path)
            return None
        return value
    def entry(value, path):
        if value is None:
            gaps.append(path)
            return None
        if not isinstance(value, dict):
            raise ValueError(path + ": expected a sourced inventory entry or null")
        if value.get("value") is None:
            gaps.append(path + ".value")
            return None
        result = number(value["value"], path + ".value")
        complete = True
        for key in ("source", "region"):
            if text(value.get(key), path + "." + key) is None:
                complete = False
        if value.get("kind") not in ("synthetic", "user", "public"):
            gaps.append(path + ".kind")
            complete = False
        if type(value.get("year")) is not int or not 1900 <= value["year"] <= 2200:
            gaps.append(path + ".year")
            complete = False
        coverage.append({"field": path, **value, "complete": complete})
        return result if complete else None
    if type(inventory.get("schema_version")) is not int or inventory.get("schema_version") != 1:
        raise ValueError("lifecycle.schema_version: expected integer 1")
    boundary = text(inventory.get("boundary_id"), "lifecycle.boundary_id")
    years_value = o.get("lifetime_years", inventory.get("lifetime_years"))
    if years_value is None:
        gaps.append("lifecycle.lifetime_years")
        years = None
    else:
        years = number(years_value, "lifecycle.lifetime_years", minimum=0.0000001)
    annual = number(o.get("annual_km", scenario["annual_km"]), "override.annual_km", minimum=0.0000001)
    if "lifetime_km" in o:
        km_value = o["lifetime_km"]
    elif ("lifetime_years" in o or "annual_km" in o) and years is not None:
        km_value = annual * years
    else:
        km_value = inventory.get("lifetime_km")
    if km_value is None:
        gaps.append("lifecycle.lifetime_km")
        lifetime = None
    else:
        lifetime = number(km_value, "lifecycle.lifetime_km", minimum=0.0000001)
    inventory["lifetime_years"], inventory["lifetime_km"] = years, lifetime
    horizon = lifetime if horizon_km is None else number(horizon_km, "horizon_km", minimum=0.0000001)
    if lifetime is not None and horizon is not None and horizon > lifetime:
        raise ValueError("horizon_km: cannot exceed the declared lifetime")
    at_end = lifetime is not None and horizon == lifetime
    scope = inventory.get("energy_factor_scope")
    if scope not in ("well_to_wheel", "split"):
        gaps.append("lifecycle.energy_factor_scope")
        scope = None
    production = inventory.get("production", {})
    if not isinstance(production, dict):
        raise ValueError("lifecycle.production: expected an object")
    breakdown = {"materials": entry(production.get("materials_kg"), "lifecycle.production.materials_kg"),
                 "assembly": entry(production.get("assembly_kg"), "lifecycle.production.assembly_kg"),
                 "initial_battery": entry(production.get("battery_kg"), "lifecycle.production.battery_kg"),
                 "distribution": entry(inventory.get("distribution_kg"), "lifecycle.distribution_kg")}
    maintenance_rate = entry(inventory.get("maintenance_kg_per_km"), "lifecycle.maintenance_kg_per_km")
    breakdown["maintenance"] = maintenance_rate * horizon if maintenance_rate is not None and horizon is not None else None
    energy_total, operation, upstream, energy_cost = 0., 0., 0., 0.
    energy_known, energy_price_known = horizon is not None and scope is not None, horizon is not None
    energy_sources = []
    if horizon is not None:
        for index, stage, km in repeated_stage_profile(scenario, horizon, annual):
            consumption = stage.get("energy_per_100km", vehicle["energy_per_100km"])
            for energy, amount in consumption.items():
                if amount == 0:
                    continue
                factor = copy.deepcopy(stage.get("factors", {}).get(energy))
                factor_override = inventory.get("energy_factors", {}).get(str(index), {}).get(energy)
                if factor_override is not None:
                    factor = resolve_factor_override(factor or {}, factor_override, f"lifecycle.energy_factors.{index}.{energy}", source_lookup, scenario)
                    inventory["energy_factors"][str(index)][energy] = copy.deepcopy(factor)
                path = f"stages[{index}].factors.{energy}"
                if not isinstance(factor, dict):
                    gaps.append(path)
                    energy_known = False
                    continue
                value = number(factor.get("value"), path + ".value")
                if factor.get("unit") != "kg CO2e/" + vehicle["energy_units"][energy]:
                    raise ValueError(path + ".unit: factor denominator mismatch")
                if scope == "well_to_wheel" and "upstream_value" in factor:
                    raise ValueError(path + ": bundled well_to_wheel factor conflicts with upstream_value (double counting)")
                up_value = 0.
                if scope == "split":
                    if factor.get("upstream_value") is None:
                        gaps.append(path + ".upstream_value")
                        energy_known = False
                    else:
                        up_value = number(factor["upstream_value"], path + ".upstream_value")
                    if not isinstance(factor.get("upstream_source"), str) or not factor["upstream_source"].strip():
                        gaps.append(path + ".upstream_source")
                        energy_known = False
                used = km / 100 * amount
                operation += used * value
                upstream += used * up_value
                energy_total += used * (value + up_value)
                price = o.get("prices", {}).get(energy, stage.get("prices", {}).get(energy))
                if price is None:
                    energy_price_known = False
                else:
                    energy_cost += used * number(price, path + ".price")
                energy_sources.append({"stage_index": index, "distance_km": km, "energy": energy, "factor": copy.deepcopy(factor), "scope": scope})
    breakdown.update(energy_total=energy_total if energy_known else None,
                     energy_operation=operation if scope == "split" else None,
                     energy_upstream=upstream if scope == "split" and energy_known else None)
    events = inventory.get("replacement_events")
    if events is None:
        gaps.append("lifecycle.replacement_events")
        events = []
        replacements_known = False
    elif not isinstance(events, list):
        raise ValueError("lifecycle.replacement_events: expected an array")
    else:
        replacements_known = True
    replacements, event_cost = 0., 0.
    event_cost_known = True
    applied, excluded, ids = [], [], set()
    for i, event in enumerate(events):
        path = f"lifecycle.replacement_events[{i}]"
        if not isinstance(event, dict):
            raise ValueError(path + ": expected an object")
        if "distance_mi" in event:
            raise ValueError(path + ".distance_mi: lifecycle event distances must use canonical distance_km only")
        event_id = event.get("id")
        if not isinstance(event_id, str) or not event_id.strip() or event_id in ids:
            raise ValueError(path + ".id: expected a unique nonempty ID")
        ids.add(event_id)
        if not isinstance(event.get("category"), str) or not event["category"].strip():
            raise ValueError(path + ".category: required")
        distance = number(event.get("distance_km"), path + ".distance_km", minimum=0.0000001)
        value = entry(event.get("emissions_kg"), path + ".emissions_kg")
        supplied_cost = number(event["cost"], path + ".cost") if event.get("cost") is not None else None
        if horizon is not None and distance <= horizon:
            if value is None:
                replacements_known = False
            else:
                replacements += value
            applied.append(copy.deepcopy(event))
            if event.get("cost") is None:
                event_cost_known = False
            else:
                event_cost += supplied_cost
        else:
            excluded.append(copy.deepcopy(event))
    breakdown["replacements"] = replacements if replacements_known else None
    end = inventory.get("end_of_life", {})
    if not isinstance(end, dict):
        raise ValueError("lifecycle.end_of_life: expected an object")
    processing = entry(end.get("processing_kg"), "lifecycle.end_of_life.processing_kg")
    credit = entry(end.get("recycling_credit_kg"), "lifecycle.end_of_life.recycling_credit_kg")
    allocation = end.get("allocation_method")
    if allocation not in ("cutoff", "avoided_burden"):
        gaps.append("lifecycle.end_of_life.allocation_method")
        allocation = None
    if allocation == "cutoff" and credit is not None and credit != 0:
        raise ValueError("lifecycle.end_of_life.recycling_credit_kg: cutoff requires an explicitly sourced zero credit")
    breakdown["end_of_life_processing"] = processing if at_end else 0.
    breakdown["recycling_credit"] = -credit if at_end and credit is not None else None if at_end else 0.
    exclusions = inventory.get("excluded_processes")
    if not isinstance(exclusions, list) or any(not isinstance(item, str) or not item.strip() for item in exclusions):
        gaps.append("lifecycle.excluded_processes")
        exclusions = []
    includes_replacements = inventory.get("maintenance_cost_includes_replacements")
    if type(includes_replacements) is not bool:
        if includes_replacements is not None:
            raise ValueError("lifecycle.maintenance_cost_includes_replacements: expected a boolean")
        includes_replacements = None
    known = math.fsum(breakdown[key] for key in COMPONENTS if breakdown[key] is not None)
    complete = not gaps and all(breakdown[key] is not None for key in COMPONENTS)
    total = known if complete else None
    breakdown["total"] = total
    freight = vehicle.get("subtype") in ("货车", "freight")
    occupancy = number(o.get("occupancy", scenario.get("occupancy")), "override.occupancy", optional=True)
    payload = number(o.get("payload_t", scenario.get("payload_t")), "override.payload_t", optional=True)
    empty = number(o.get("empty_ratio", scenario.get("empty_ratio", 0)), "override.empty_ratio", maximum=1)
    service = horizon * payload * (1 - empty) if freight and horizon and payload else horizon * occupancy if not freight and horizon and occupancy else None
    cost = scenario.get("cost", {})
    tco_gaps = ["cost." + key for key in ("purchase", "maintenance_per_year", "residual") if cost.get(key) is None]
    if not energy_price_known:
        tco_gaps.append("energy_prices")
    if includes_replacements is None:
        tco_gaps.append("lifecycle.maintenance_cost_includes_replacements")
    if includes_replacements is False and not event_cost_known:
        tco_gaps.append("replacement_event_costs")
    if years is None or lifetime is None:
        tco_gaps.append("lifetime")
    tco = None
    if not tco_gaps:
        observed_years = years * horizon / lifetime
        tco = cost["purchase"] + energy_cost + cost["maintenance_per_year"] * observed_years - (cost["residual"] if at_end else 0) + (event_cost if includes_replacements is False else 0)
    if not all(math.isfinite(value) for value in breakdown.values() if value is not None):
        raise ValueError("lifecycle: arithmetic overflow")
    return {"coverage": "complete" if complete and at_end else "observation_period" if complete else "incomplete", "inventory_complete": complete,
            "coverage_statement": "Complete only under the declared boundary; not ISO verification or a GREET model result",
            "boundary_id": boundary, "allocation_method": allocation, "energy_factor_scope": scope,
            "lifetime_km": lifetime, "lifetime_years": years, "horizon_km": horizon, "end_of_life_applied": at_end,
            "lifecycle_breakdown_kg": breakdown, "total_kg": total, "known_subtotal_kg": known,
            "g_per_vehicle_km": total * 1000 / horizon if total is not None and horizon else None,
            "transport_work": service, "g_per_transport_unit": total * 1000 / service if total is not None and service else None,
            "missing": list(dict.fromkeys(gaps)), "source_coverage": coverage, "energy_sources": energy_sources,
            "applied_replacement_events": applied, "excluded_replacement_events": excluded, "excluded_processes": exclusions,
            "tco": tco, "energy_cost": energy_cost if energy_price_known else None, "tco_missing": tco_gaps, "replacement_cost_added": event_cost if includes_replacements is False and event_cost_known else 0 if includes_replacements is True else None,
            "maintenance_cost_includes_replacements": includes_replacements, "inventory": inventory}


def compare_lifecycle(data, scenario_ids=None, overrides=None, *, lang="zh", units="metric"):
    result = compare(data, scenario_ids, overrides, lang=lang, units=units)
    result["analysis_basis"] = "lifecycle"
    scenarios = {s["id"]: s for s in data["scenarios"]}
    vehicles = {v["id"]: v for v in data["vehicles"]}
    for row in result["rows"]:
        s = scenarios[row["scenario_id"]]
        life = calculate_lifecycle(vehicles[s["vehicle_id"]], s, (overrides or {}).get(s["id"]), sources=data["sources"])
        row["lifecycle"] = life
        row["lifecycle_total_kg"] = life["total_kg"]
        row["lifecycle_g_per_vehicle_km"] = life.get("g_per_vehicle_km")
        row["lifecycle_g_per_transport_unit"] = life.get("g_per_transport_unit")
        row["lifecycle_tco"] = life["tco"]
        row["display"]["lifecycle_g_per_vehicle_distance"] = life.get("g_per_vehicle_km") * (KM_PER_MILE if units == "us" else 1) if life.get("g_per_vehicle_km") is not None else None
        factor = KM_PER_MILE * (TONNES_PER_SHORT_TON if row["transport_unit"] in ("吨公里", "tonne-km") else 1) if units == "us" else 1
        row["display"]["lifecycle_g_per_transport_unit"] = life.get("g_per_transport_unit") * factor if life.get("g_per_transport_unit") is not None else None
    for row in result["rows"]:
        life = row["lifecycle"]
        peers = [r for r in result["rows"] if all(r[key] == row[key] for key in ("market", "currency", "currency_year", "year", "region", "test_cycle", "transport_unit")) and
                 all(r["lifecycle"].get(key) == life.get(key) for key in ("boundary_id", "allocation_method", "energy_factor_scope", "lifetime_years")) and
                 set(r["lifecycle"]["excluded_processes"]) == set(life["excluded_processes"])]
        base = peers[0] if peers else row
        a, b = base["lifecycle"], life
        row["lifecycle_equal_service_baseline_id"] = base["scenario_id"]
        row["lifecycle_equal_service_saving_kg"] = ((a["g_per_transport_unit"] - b["g_per_transport_unit"]) * a["transport_work"] / 1000
            if a.get("coverage") == b.get("coverage") == "complete" and a.get("g_per_transport_unit") is not None and b.get("g_per_transport_unit") is not None else None)
    return result


def export_lifecycle_crossover(data, scenario_id, **options):
    from .model import export_crossover
    overrides = options.pop("overrides", {}) or {}
    scenario = next((s for s in data["scenarios"] if s["id"] == scenario_id), None)
    if scenario is None:
        raise ValueError("scenario_id: scenario not found")
    vehicle = next(v for v in data["vehicles"] if v["id"] == scenario["vehicle_id"])
    analysis = calculate_lifecycle(vehicle, scenario, overrides, sources=data["sources"])
    if analysis["coverage"] != "complete":
        raise ValueError("lifecycle: complete lifetime inventory required: " + ", ".join(analysis["missing"]))
    if type(analysis["inventory"].get("maintenance_cost_includes_replacements")) is not bool:
        raise ValueError("lifecycle.maintenance_cost_includes_replacements: explicit boolean required for crossover export")
    if "evaluation_years" in options and not math.isclose(options["evaluation_years"], analysis["lifetime_years"]):
        raise ValueError("evaluation_years must match lifecycle.lifetime_years")
    inventory = copy.deepcopy(analysis["inventory"])
    inventory["replacement_events"] = [e for e in inventory["replacement_events"] if e["distance_km"] <= analysis["lifetime_km"]]
    production_total = sum(inventory["production"][key]["value"] for key in ("materials_kg", "assembly_kg", "battery_kg"))
    options["evaluation_years"] = analysis["lifetime_years"]
    options["manufacturing_baseline"] = production_total
    delta = options.get("manufacturing_delta", 600)
    exported = export_crossover(data, scenario_id, **options)
    exported["evaluation_years"] = analysis["lifetime_years"]
    original_exports = exported["stages"]
    energy = options.get("energy")
    if energy is None:
        energy = "gasoline" if vehicle["energy_per_100km"].get("gasoline", 0) > 0 else next(key for key, value in vehicle["energy_per_100km"].items() if value > 0)
    reduction_ratio = 1 - options.get("reduction", 1) / vehicle["energy_per_100km"][energy]
    exported["stages"] = []
    for index, original, distance in repeated_stage_profile(scenario, analysis["lifetime_km"], overrides.get("annual_km", scenario["annual_km"])):
        stage = copy.deepcopy(original_exports[index])
        for energy_key, factor_override in inventory.get("energy_factors", {}).get(str(index), {}).items():
            if energy_key in stage["factors"]:
                resolved = resolve_factor_override(original["factors"][energy_key], factor_override, f"lifecycle.energy_factors.{index}.{energy_key}", {source["id"]: source for source in data["sources"]}, scenario)
                stage["factors"][energy_key].update({key: value for key, value in resolved.items() if key != "source_id"})
        stage["distance_km"] = distance
        baseline_energy = copy.deepcopy(original.get("energy_per_100km", vehicle["energy_per_100km"]))
        improved_energy = copy.deepcopy(baseline_energy)
        improved_energy[energy] = improved_energy.get(energy, 0) * reduction_ratio
        stage.update(baseline_energy_per_100km=baseline_energy, improved_energy_per_100km=improved_energy)
        exported["stages"].append(stage)
    exported["baseline"]["lifecycle"] = inventory
    changed = copy.deepcopy(inventory)
    changed["production"]["materials_kg"]["value"] += number(delta, "manufacturing_delta")
    changed["production"]["materials_kg"].update(kind="synthetic", source="Synthetic counterfactual: baseline material inventory plus additional manufacturing assumption")
    exported["improved"]["lifecycle"] = changed
    exported["provenance"]["lifecycle_assumptions"] = "Both scenarios retain explicitly shared distribution, maintenance, replacement and end-of-life assumptions; the chosen energy rate and material production delta differ. All demo lifecycle quantities are synthetic, including official-vehicle operating scenarios."
    exported["provenance"]["omitted_events_after_lifetime"] = analysis["excluded_replacement_events"]
    exported["provenance"]["inventory_coverage"] = "complete under the declared boundary only"
    return exported
