"""Original synthetic lifecycle inventories, never official vehicle LCA data."""
import copy


def attach_lifecycle(data):
    vehicles = {vehicle["id"]: vehicle for vehicle in data["vehicles"]}
    for scenario in data["scenarios"]:
        vehicle = vehicles[scenario["vehicle_id"]]
        power = vehicle["powertrain"].upper()
        if "PHEV" in power:
            kind = "PHEV"
        elif "HEV" in power:
            kind = "HEV"
        elif "BEV" in power or "纯电" in power:
            kind = "BEV"
        else:
            kind = "ICE"
        commercial = vehicle["category"] in ("商用车", "commercial")
        scale = 3 if commercial else 1
        values = {"ICE": (5000, 1200, 100, .012), "BEV": (5000, 1500, 7000, .008), "HEV": (5200, 1300, 1500, .010), "PHEV": (5300, 1400, 3500, .011)}[kind]
        market = scenario.get("market", "US" if scenario["currency"] == "USD" else "CN")
        source = f"Original synthetic {market} {kind} lifecycle scenario in examples/lifecycle_demo.py; not manufacturer/EPA/Audi data, GREET output, or an ISO verification"
        def entry(value):
            return {"value": value, "source": source, "kind": "synthetic", "year": int(scenario["year"]), "region": scenario["region"]}
        events = []
        if kind != "ICE":
            replacement_kg = {"BEV": 5600, "HEV": 1000, "PHEV": 2500}[kind] * scale
            price = {"BEV": 3500, "HEV": 1000, "PHEV": 2000}[kind] * scale
            if scenario["currency"] == "CNY":
                price = {"BEV": 20000, "HEV": 6000, "PHEV": 12000}[kind] * scale
            events.append({"id": "battery-1", "distance_km": 150000 if kind == "HEV" else 120000, "category": "battery_replacement", "emissions_kg": entry(replacement_kg), "cost": price})
        scenario["lifecycle"] = {"schema_version": 1, "boundary_id": "vehicle-fuel-cradle-to-grave-v1", "lifetime_km": scenario["annual_km"] * 15, "lifetime_years": 15,
            "energy_factor_scope": "well_to_wheel", "production": {"materials_kg": entry(values[0] * scale), "assembly_kg": entry(values[1] * scale), "battery_kg": entry(values[2] * scale)},
            "distribution_kg": entry(150 * scale), "maintenance_kg_per_km": entry(values[3] * scale), "replacement_events": events,
            "end_of_life": {"processing_kg": entry(300 * scale), "recycling_credit_kg": entry(0), "allocation_method": "cutoff"},
            "excluded_processes": ["road construction", "charging-station construction", "user travel unrelated to vehicle operation"], "maintenance_cost_includes_replacements": False,
            "factor_assumption_note": "For this synthetic lifecycle scenario, the existing demonstration energy factors are explicitly treated as bundled well-to-wheel CO2e factors, used once. They are not verified full fuel-cycle factors for the real vehicle; replace them with sourced, boundary-compatible factors before drawing empirical conclusions.",
            "powertrain_assumption": kind + ": initial battery is separately listed; replacement emissions include the replaced component's production and disposal and are not added again in final disposal."}
    return data
