"""Rebuild US examples from source-native EPA facts and explicit assumptions."""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KM = 1.609344
GAL = 3.785411784
BASE = json.loads((ROOT / "china_vehicle_benchmark/data/demo.json").read_text(encoding="utf-8"))
SOURCE = {"id": "us-assumptions", "institution": "Project contributors (synthetic assumptions)", "url": "about:blank", "locator": "examples/generate_us.py: US operating conditions and hypothetical commercial variants", "year": 2024, "region": "United States (illustrative)", "unit": "USD; USgal; kWh; mi; metric tonnes internally", "boundary": "Synthetic harmonized well-to-wheel CO2e: gasoline 3 kg/L; diesel 3.3 kg/L; electricity 0.4 kg/kWh. Not EPA tailpipe CO2 or a certified lifecycle inventory.", "reuse": "Original synthetic data: CC0-1.0"}
DATA = {"schema_version": 1, "market": "US", "title": "US vehicle operating emissions workbench", "sources": [SOURCE], "vehicles": [], "scenarios": []}
LABELS = {"轿车": "sedan", "SUV": "SUV", "MPV": "MPV", "载货车": "rigid truck", "牵引车": "semitrailer tractor", "客车": "commercial bus", "轻卡": "light truck", "中卡": "medium truck", "重卡": "heavy truck", "汽油": "ICE gasoline", "柴油": "ICE diesel", "纯电": "BEV", "油电混动 HEV": "HEV", "插电混动 PHEV": "PHEV"}
for original in BASE["vehicles"]:
    if original["energy_kind"] != "合成示例":
        continue
    v = copy.deepcopy(original)
    old_id = v["id"]
    label = LABELS[v.get("mass_class") or v["body"]]
    if v["body"] == "牵引车":
        label = "heavy semitrailer tractor"
    v.update(id="us-" + old_id, market="US", name="Synthetic " + label + " / " + LABELS[v["powertrain"]], original_name="Hypothetical demonstration, not an on-sale vehicle", model_year=2024, category="passenger" if v["category"] == "乘用车" else "commercial", subtype="freight" if v.get("subtype") == "货车" else "bus" if v.get("subtype") == "客车" else None, body=LABELS[v["body"]], mass_class=LABELS.get(v["mass_class"]), powertrain=LABELS[v["powertrain"]], gross_mass_kg=None, classification_standard="Project sample categories; US GVWR class and FMVSS category not verified", classification_status="Hypothetical configuration; not an EPA or FMVSS classification determination", consumption_basis="synthetic", energy_kind="synthetic", test_cycle="Synthetic matched operating cycle", source_ids=["us-assumptions"])
    DATA["vehicles"].append(v)
    original_s = next(s for s in BASE["scenarios"] if s["vehicle_id"] == old_id)
    s = copy.deepcopy(original_s)
    annual = s["annual_km"] * KM
    s.update(id=v["id"] + "-operation", vehicle_id=v["id"], market="US", region="United States (illustrative)", year=2024, currency="USD", currency_year=2024, use="Personal travel" if v["category"] == "passenger" else "Freight delivery" if v["subtype"] == "freight" else "Passenger service", annual_km=annual, energy_kind="synthetic", price_kind="user", factor_kind="synthetic", boundary=SOURCE["boundary"], source_ids=["us-assumptions"], assumption_note="Synthetic US operating conditions; no currency conversion from Chinese prices")
    purchase = 30000 if v["category"] == "passenger" else 100000
    s["cost"] = {"purchase": purchase, "maintenance_per_year": 600 if v["category"] == "passenger" else 3000, "residual": purchase * .2}
    s["stages"] = [{"name": "Annual operation", "km": annual, "factors": {e: {"value": .4 if e == "electricity" else 3.3 if e == "diesel" else 3, "unit": "kg CO2e/" + v["energy_units"][e], "source_id": "us-assumptions"} for e in v["energy_per_100km"]}, "prices": {e: .16 if e == "electricity" else 3.5 / GAL for e in v["energy_per_100km"]}}]
    DATA["scenarios"].append(s)


def public(epa_id, name, powertrain, energy, native, category):
    source_id = "epa-" + str(epa_id)
    DATA["sources"].append({"id": source_id, "institution": "US EPA / US Department of Energy, FuelEconomy.gov", "url": f"https://www.fueleconomy.gov/ws/rest/vehicle/{epa_id}", "locator": "MY2024 vehicle record " + str(epa_id) + "; source-native fields: " + json.dumps(native), "year": 2024, "region": "United States", "unit": "mpg (US); kWh/100 mi; MPGe where explicitly noted", "boundary": "EPA nominal fuel economy and mode-specific energy, not harmonized CO2e factors", "reuse": "US federal factual vehicle data; retain official attribution and field definitions; no logos or full source document redistributed"})
    vid = "epa-" + str(epa_id)
    v = {"id": vid, "market": "US", "name": name, "original_name": name, "model_year": 2024, "category": "passenger", "subtype": None, "body": "sedan", "mass_class": None, "structure": "passenger car", "powertrain": powertrain, "gross_mass_kg": None, "classification_standard": "EPA FuelEconomy.gov VClass: " + category + "; not a Chinese GB/GA classification", "classification_status": "EPA VClass preserved; FMVSS category not independently assessed", "energy_per_100km": energy, "energy_units": {e: "kWh" if e == "electricity" else "L" for e in energy}, "energy_kind": "public" if powertrain != "PHEV" else "user", "consumption_basis": "nominal" if powertrain != "PHEV" else "synthetic", "test_cycle": "EPA combined (nominal)", "source_ids": [source_id], "source_native": native}
    s = {"id": vid + "-operation", "vehicle_id": vid, "market": "US", "region": "United States (illustrative)", "year": 2024, "currency": "USD", "currency_year": 2024, "use": "Personal travel", "annual_km": 12000 * KM, "occupancy": 1.5, "payload_t": None, "empty_ratio": 0, "evaluation_years": 5, "energy_kind": "public" if powertrain != "PHEV" else "user", "price_kind": "user", "factor_kind": "synthetic", "boundary": SOURCE["boundary"], "source_ids": [source_id, "us-assumptions"], "cost": {"purchase": None, "maintenance_per_year": None, "residual": None}, "assumption_note": "12000 mi/year, 1.5 occupants, USD 3.50/USgal and 0.16/kWh are user assumptions; use-phase CO2e uses synthetic harmonized factors, not EPA tailpipe CO2", "stages": [{"name": "Annual nominal operating proxy", "km": 12000 * KM, "factors": {e: {"value": .4 if e == "electricity" else 3, "unit": "kg CO2e/" + v["energy_units"][e], "source_id": "us-assumptions"} for e in energy}, "prices": {e: .16 if e == "electricity" else 3.5/GAL for e in energy}}]}
    DATA["vehicles"].append(v)
    DATA["scenarios"].append(s)
    return v, s


public(47343, "2024 Toyota Corolla / ICE", "ICE gasoline", {"gasoline": 100 * GAL / (35 * KM)}, {"comb08": 35, "fuel_economy_unit": "US mpg", "VClass": "Compact Cars", "displ": 2.0, "trany": "Automatic (AV-S10)", "drive": "Front-Wheel Drive"}, "Compact Cars")
public(47243, "2024 Toyota Prius / HEV", "HEV", {"gasoline": 100 * GAL / (57 * KM)}, {"comb08": 57, "fuel_economy_unit": "US mpg", "VClass": "Midsize Cars", "drive": "Front-Wheel Drive", "trany": "Automatic (variable gear ratios)"}, "Midsize Cars")
public(47909, "2024 Tesla Model 3 RWD / BEV", "BEV", {"electricity": 25.4472 / KM}, {"combE": 25.4472, "energy_unit": "kWh/100 mi", "comb08": 132, "comb08_unit": "MPGe, not gasoline mpg", "drive": "Rear-Wheel Drive", "trany": "Automatic (A1)"}, "Midsize Cars")
v, s = public(47500, "2024 Toyota Prius Prime / PHEV", "PHEV", {"gasoline": .5 * 100 * GAL / (48 * KM), "electricity": .5 * 29 / KM}, {"comb08": 48, "comb08_unit": "US mpg, charge-sustaining mode", "combE": 29, "combE_unit": "kWh/100 mi, charge-depleting mode", "combinedCD": 0, "combinedCD_unit": "USgal/100 mi", "combinedUF": .677, "phevComb": 79, "phevComb_unit": "MPGe, not gasoline mpg", "rangeA": 40, "rangeA_unit": "mi", "phevBlended": True}, "Midsize Cars")
s["assumption_note"] += "; illustrative 50% charge-depleting + 50% charge-sustaining distance; EPA combinedUF=.677 retained as source fact, not applied as the assumed share"
s["test_cycle"] = "EPA combined (nominal)"
factors = s["stages"][0]["factors"]
prices = s["stages"][0]["prices"]
s["stages"] = [{"name": "Charge-depleting (50% assumed distance)", "km": 6000 * KM, "energy_per_100km": {"gasoline": 0, "electricity": 29/KM}, "factors": copy.deepcopy(factors), "prices": prices}, {"name": "Charge-sustaining (50% assumed distance)", "km": 6000 * KM, "energy_per_100km": {"gasoline": 100*GAL/(48*KM), "electricity": 0}, "factors": copy.deepcopy(factors), "prices": prices}]
DATA["scenarios"] = DATA["scenarios"][-4:] + DATA["scenarios"][:-4]
from lifecycle_demo import attach_lifecycle
attach_lifecycle(DATA)
text = json.dumps(DATA, ensure_ascii=False, indent=2) + "\n"
(ROOT / "china_vehicle_benchmark/data/us.json").write_text(text, encoding="utf-8")
(ROOT / "examples/us-dataset.json").write_text(text, encoding="utf-8")
print("Generated US", len(DATA["vehicles"]), len(DATA["scenarios"]))
