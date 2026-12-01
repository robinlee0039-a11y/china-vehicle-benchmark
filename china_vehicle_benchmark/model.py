"""Unit-aware use-phase analysis. No remote requests, no external dependencies."""

from __future__ import annotations

import copy
import csv
import io
import json
import math
from pathlib import Path

from .units import present_row, KM_PER_MILE

ENERGY_UNITS = {"gasoline": "L", "diesel": "L", "electricity": "kWh", "hydrogen": "kg", "natural_gas": "kg"}
DATA_KINDS = {"公开实值", "用户输入", "合成示例", "public", "user", "synthetic"}


def number(value, path, *, minimum=0, maximum=None, optional=False):
    if optional and value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{path}: 应为有限数字")
    if value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{path}: 超出允许范围 [{minimum}, {maximum if maximum is not None else '∞'}]")
    return float(value)


def required_text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}: 缺少文本")
    return value


def validate_dataset(data):
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data.get("schema_version") != 1:
        raise ValueError("schema_version: 必须为 1")
    for table in ("vehicles", "scenarios", "sources"):
        if not isinstance(data.get(table), list):
            raise ValueError(f"{table}: 必须为数组")
    sources = {}
    for i, source in enumerate(data["sources"]):
        if not isinstance(source, dict):
            raise ValueError(f"sources[{i}]: 应为对象")
        sid = required_text(source.get("id"), f"sources[{i}].id")
        if sid in sources:
            raise ValueError(f"sources[{i}].id: 重复 ID {sid}")
        sources[sid] = source
        for key in ("institution", "url", "locator", "year", "region", "unit", "boundary", "reuse"):
            if source.get(key) is None or source.get(key) == "":
                raise ValueError(f"sources[{i}].{key}: 缺少来源信息")
    vehicles = {}
    for i, vehicle in enumerate(data["vehicles"]):
        path = f"vehicles[{i}]"
        if not isinstance(vehicle, dict):
            raise ValueError(path + ": 应为对象")
        vid = required_text(vehicle.get("id"), path + ".id")
        if vid in vehicles:
            raise ValueError(path + ".id: 配置 ID 重复")
        vehicles[vid] = vehicle
        for key in ("name", "category", "body", "powertrain", "classification_standard", "classification_status", "test_cycle"):
            required_text(vehicle.get(key), path + "." + key)
        if vehicle["category"] not in ("乘用车", "商用车", "passenger", "commercial"):
            raise ValueError(path + ".category: 只接受乘用车或商用车")
        if vehicle.get("energy_kind") not in DATA_KINDS:
            raise ValueError(path + ".energy_kind: 未知数据性质")
        if vehicle.get("consumption_basis") not in ("标称", "实测", "合成", "nominal", "measured", "synthetic"):
            raise ValueError(path + ".consumption_basis: 必须为标称、实测或合成")
        number(vehicle.get("model_year"), path + ".model_year", minimum=1900, maximum=2200, optional=True)
        number(vehicle.get("gross_mass_kg"), path + ".gross_mass_kg", optional=True)
        if not isinstance(vehicle.get("energy_per_100km"), dict) or not vehicle["energy_per_100km"]:
            raise ValueError(path + ".energy_per_100km: 缺少能源用量")
        if not isinstance(vehicle.get("energy_units"), dict):
            raise ValueError(path + ".energy_units: 应为对象")
        if not isinstance(vehicle.get("source_ids", []), list) or any(not isinstance(sid, str) for sid in vehicle.get("source_ids", [])):
            raise ValueError(path + ".source_ids: 应为来源 ID 数组")
        for energy, amount in vehicle["energy_per_100km"].items():
            number(amount, path + ".energy_per_100km." + energy)
            if energy not in ENERGY_UNITS or vehicle.get("energy_units", {}).get(energy) != ENERGY_UNITS[energy]:
                raise ValueError(path + ".energy_units." + energy + ": 能源单位不匹配")
        for sid in vehicle.get("source_ids", []):
            if sid not in sources:
                raise ValueError(path + ".source_ids: 来源不存在 " + sid)
    seen = set()
    for i, scenario in enumerate(data["scenarios"]):
        path = f"scenarios[{i}]"
        if not isinstance(scenario, dict):
            raise ValueError(path + ": 应为对象")
        sid = required_text(scenario.get("id"), path + ".id")
        if sid in seen:
            raise ValueError(path + ".id: 场景 ID 重复")
        seen.add(sid)
        if scenario.get("vehicle_id") not in vehicles:
            raise ValueError(path + ".vehicle_id: 不存在的配置")
        vehicle = vehicles[scenario["vehicle_id"]]
        if not isinstance(scenario.get("source_ids", []), list) or any(not isinstance(sid, str) for sid in scenario.get("source_ids", [])):
            raise ValueError(path + ".source_ids: 应为来源 ID 数组")
        for key in ("region", "use", "currency", "boundary"):
            required_text(scenario.get(key), path + "." + key)
        if scenario["currency"] not in ("CNY", "USD"):
            raise ValueError(path + ".currency: 仅接受 CNY 或 USD")
        market = scenario.get("market", "US" if scenario["currency"] == "USD" else "CN")
        if market not in ("CN", "US") or scenario["currency"] != {"CN": "CNY", "US": "USD"}[market]:
            raise ValueError(path + ".currency: 场景市场与币种不匹配")
        for key in ("energy_kind", "price_kind", "factor_kind"):
            if scenario.get(key) not in DATA_KINDS:
                raise ValueError(path + "." + key + ": 未知数据性质")
        if scenario.get("consumption_basis", vehicle["consumption_basis"]) not in ("标称", "实测", "合成", "nominal", "measured", "synthetic"):
            raise ValueError(path + ".consumption_basis: 必须为标称、实测或合成")
        number(scenario.get("year"), path + ".year", minimum=1900, maximum=2200)
        number(scenario.get("currency_year"), path + ".currency_year", minimum=1900, maximum=2200)
        for key in ("annual_km", "evaluation_years"):
            number(scenario.get(key), path + "." + key, minimum=0.0000001)
        number(scenario.get("empty_ratio", 0), path + ".empty_ratio", maximum=1)
        for key in ("occupancy", "payload_t"):
            number(scenario.get(key), path + "." + key, optional=True)
        cost = scenario.get("cost", {})
        if not isinstance(cost, dict):
            raise ValueError(path + ".cost: 应为对象")
        for key in ("purchase", "maintenance_per_year", "residual"):
            number(cost.get(key), path + ".cost." + key, optional=True)
        stages = scenario.get("stages")
        if not isinstance(stages, list) or not stages:
            raise ValueError(path + ".stages: 至少一个行驶阶段")
        for j, stage in enumerate(stages):
            sp = path + f".stages[{j}]"
            if not isinstance(stage, dict):
                raise ValueError(sp + ": 应为对象")
            number(stage.get("km"), sp + ".km", minimum=0.0000001)
            for mapping in ("factors", "prices"):
                if not isinstance(stage.get(mapping, {}), dict):
                    raise ValueError(sp + "." + mapping + ": 应为对象")
            for energy, factor in stage.get("factors", {}).items():
                if not isinstance(factor, dict) or factor.get("source_id") not in sources:
                    raise ValueError(sp + ".factors." + energy + ": 缺少有效来源")
            consumption = stage.get("energy_per_100km", vehicle["energy_per_100km"])
            if not isinstance(consumption, dict) or not consumption:
                raise ValueError(sp + ".energy_per_100km: 必须为非空对象")
            for energy, amount in consumption.items():
                number(amount, sp + ".energy_per_100km." + energy)
                if energy not in vehicle["energy_per_100km"]:
                    raise ValueError(sp + ": 阶段能源未在车型配置定义 " + energy)
                if amount > 0:
                    factor = stage.get("factors", {}).get(energy)
                    if not isinstance(factor, dict):
                        raise ValueError(sp + ".factors." + energy + ": 缺少非零能耗的因子")
                    number(factor.get("value"), sp + ".factors." + energy + ".value")
                    if factor.get("unit") != "kg CO2e/" + ENERGY_UNITS[energy]:
                        raise ValueError(sp + ".factors." + energy + ".unit: 因子分母不匹配")
                    if factor.get("source_id") not in sources:
                        raise ValueError(sp + ".factors." + energy + ".source_id: 来源不存在")
                number(stage.get("prices", {}).get(energy), sp + ".prices." + energy, optional=True)
        if not math.isclose(sum(s["km"] for s in stages), scenario["annual_km"], rel_tol=1e-8, abs_tol=1e-5):
            raise ValueError(path + ".stages: 分阶段里程之和必须等于 annual_km")
        for sid in scenario.get("source_ids", []):
            if sid not in sources:
                raise ValueError(path + ".source_ids: 来源不存在 " + sid)
    return data


def load_dataset(path=None, market="CN"):
    path = Path(path) if path else Path(__file__).parent / "data" / ("us.json" if market == "US" else "demo.json")
    return validate_dataset(json.loads(path.read_text(encoding="utf-8-sig")))


def calculate(vehicle, scenario, overrides=None):
    """Annual stage shares are preserved when annual kilometres are changed."""
    o = overrides or {}
    if not isinstance(o, dict) or not isinstance(o.get("prices", {}), dict):
        raise ValueError("overrides: 应为对象，prices 也应为对象")
    annual_km = number(o.get("annual_km", scenario["annual_km"]), "override.annual_km", minimum=0.0000001)
    occupancy = number(o.get("occupancy", scenario.get("occupancy")), "override.occupancy", optional=True)
    payload = number(o.get("payload_t", scenario.get("payload_t")), "override.payload_t", optional=True)
    empty_ratio = number(o.get("empty_ratio", scenario.get("empty_ratio", 0)), "override.empty_ratio", maximum=1)
    years = number(o.get("evaluation_years", scenario["evaluation_years"]), "override.evaluation_years", minimum=0.0000001)
    emissions = 0.0
    energy_fee = 0.0
    price_missing = False
    energy_use = {}
    stages = []
    for stage in scenario["stages"]:
        km = stage["km"] / scenario["annual_km"] * annual_km
        stage_emission = 0.0
        for energy, amount in stage.get("energy_per_100km", vehicle["energy_per_100km"]).items():
            use = km / 100 * amount
            energy_use[energy] = energy_use.get(energy, 0) + use
            factor = stage.get("factors", {}).get(energy, {}).get("value", 0)
            stage_emission += use * factor
            price = o.get("prices", {}).get(energy, stage.get("prices", {}).get(energy))
            if price is None and use > 0:
                price_missing = True
            elif price is not None:
                energy_fee += use * number(price, "override.prices." + energy)
        emissions += stage_emission
        stages.append({"name": stage.get("name", "行驶阶段"), "km": km, "emissions_kg": stage_emission,
                       "energy_per_100km": stage.get("energy_per_100km", vehicle["energy_per_100km"]),
                       "prices": {energy: o.get("prices", {}).get(energy, stage.get("prices", {}).get(energy)) for energy in stage.get("energy_per_100km", vehicle["energy_per_100km"])},
                       "factors": stage["factors"]})
    energy_fee = None if price_missing else energy_fee
    freight = vehicle.get("subtype") in ("货车", "freight")
    service = annual_km * payload * (1 - empty_ratio) if freight and payload and empty_ratio < 1 else (annual_km * occupancy if not freight and occupancy else None)
    denominator = ("tonne-km" if freight else "passenger-km") if scenario["currency"] == "USD" else ("吨公里" if freight else "人公里")
    intensity = emissions * 1000 / service if service else None
    cost = scenario.get("cost", {})
    tco = None
    if energy_fee is not None and all(cost.get(k) is not None for k in ("purchase", "maintenance_per_year", "residual")):
        tco = cost["purchase"] + years * (energy_fee + cost["maintenance_per_year"]) - cost["residual"]
    result = {
        "scenario_id": scenario["id"], "market": scenario.get("market", "US" if scenario["currency"] == "USD" else "CN"), "vehicle_id": vehicle["id"], "name": vehicle["name"], "use": scenario["use"],
        "category": vehicle["category"], "body": vehicle["body"], "subtype": vehicle.get("subtype"), "mass_class": vehicle.get("mass_class"),
        "powertrain": vehicle["powertrain"], "region": scenario["region"], "year": scenario["year"], "test_cycle": scenario.get("test_cycle", vehicle["test_cycle"]),
        "consumption_basis": scenario.get("consumption_basis", vehicle["consumption_basis"]), "energy_kind": scenario["energy_kind"], "price_kind": ("user" if scenario["currency"] == "USD" else "用户输入") if o.get("prices") else scenario["price_kind"], "factor_kind": scenario["factor_kind"],
        "nominal_energy_per_100km": vehicle["energy_per_100km"] if vehicle["consumption_basis"] in ("标称", "nominal") else None,
        "measured_energy_per_100km": {e: u / annual_km * 100 for e, u in energy_use.items()} if scenario.get("consumption_basis", vehicle["consumption_basis"]) in ("实测", "measured") else None,
        "annual_km": annual_km, "energy_per_100km": {e: u / annual_km * 100 for e, u in energy_use.items()}, "energy_units": vehicle["energy_units"],
        "annual_emissions_kg": emissions, "g_per_vehicle_km": emissions * 1000 / annual_km,
        "annual_energy_cost": energy_fee, "cost_per_vehicle_km": energy_fee / annual_km if energy_fee is not None else None,
        "transport_work": service, "transport_unit": denominator, "g_per_transport_unit": intensity,
        "cost_per_transport_unit": energy_fee / service if energy_fee is not None and service else None,
        "occupancy": occupancy, "payload_t": payload, "empty_ratio": empty_ratio, "evaluation_years": years,
        "tco": tco, "cost": cost, "currency": scenario["currency"], "currency_year": scenario["currency_year"], "boundary": scenario["boundary"],
        "source_ids": list(dict.fromkeys(vehicle.get("source_ids", []) + scenario.get("source_ids", []) + [f["source_id"] for s in scenario["stages"] for f in s.get("factors", {}).values()])),
        "stages": stages,
        "missing": [label for label, val in (("能源价格", energy_fee), ("实际载荷或乘员", service), ("TCO 成本项", tco)) if val is None],
    }

    if scenario["currency"] == "CNY":
        result.update(annual_energy_cost_cny=energy_fee, cny_per_vehicle_km=result["cost_per_vehicle_km"], cny_per_transport_unit=result["cost_per_transport_unit"], tco_cny=tco)
    return result


def compare(data, scenario_ids=None, overrides=None, *, lang="zh", units="metric"):
    validate_dataset(data)
    if lang not in ("zh", "en") or units not in ("metric", "us"):
        raise ValueError("lang must be zh/en and units must be metric/us")
    if overrides is not None and not isinstance(overrides, dict):
        raise ValueError("overrides: 应为场景 ID 到覆盖条件的对象")
    vehicles = {v["id"]: v for v in data["vehicles"]}
    lookup = {s["id"]: s for s in data["scenarios"]}
    if scenario_ids is not None and (not isinstance(scenario_ids, (list, tuple)) or any(not isinstance(sid, str) for sid in scenario_ids)):
        raise ValueError("scenario_ids: 应为字符串数组")
    ids = list(lookup) if scenario_ids is None else list(scenario_ids)
    if len(ids) != len(set(ids)):
        raise ValueError("scenario_ids: 不能重复")
    if any(sid not in lookup for sid in ids):
        raise ValueError("scenario_ids: 包含不存在的场景")
    rows = [calculate(vehicles[lookup[sid]["vehicle_id"]], lookup[sid], (overrides or {}).get(sid, {})) for sid in ids]
    # Separate passenger and freight and compare only a common year/region/cycle/boundary.
    for row in rows:
        peers = [r for r in rows if all(r[k] == row[k] for k in ("transport_unit", "market", "currency", "currency_year", "year", "region", "test_cycle", "boundary"))]
        base = peers[0] if peers else row
        row["equal_service_baseline_id"] = base["scenario_id"]
        row["equal_service_annual_saving_kg"] = ((base["g_per_transport_unit"] - row["g_per_transport_unit"]) * base["transport_work"] / 1000
                                                if base["g_per_transport_unit"] is not None and row["g_per_transport_unit"] is not None else None)
        row["equal_service_reference_work"] = base["transport_work"]
        if lang == "en":
            missing_labels = {"能源价格": "Energy price", "实际载荷或乘员": "Actual payload or occupancy", "TCO 成本项": "TCO cost inputs"}
            row["missing"] = [missing_labels.get(item, item) for item in row["missing"]]
        row["display"] = present_row(row, units)
    currencies = sorted({r["currency"] for r in rows})
    return {"schema_version": 1, "lang": lang, "display_units": units, "configuration_count": len({r["vehicle_id"] for r in rows}), "scenario_count": len(rows),
            "sample_only": True, "currency": currencies[0] if len(currencies) == 1 else None, "currencies": currencies, "rows": rows,
            "sources": [s for s in data["sources"] if any(s["id"] in r["source_ids"] for r in rows)]}


def export_csv(result):
    out = io.StringIO(newline="")
    fields = ["market", "annual_energy_cost", "cost_per_vehicle_km", "cost_per_transport_unit", "tco", "display_json", "scenario_id", "vehicle_id", "name", "use", "category", "body", "mass_class", "powertrain", "region", "year", "test_cycle", "consumption_basis", "energy_kind", "price_kind", "factor_kind", "annual_km", "energy_per_100km", "nominal_energy_per_100km", "measured_energy_per_100km", "energy_units", "annual_emissions_kg", "g_per_vehicle_km", "annual_energy_cost_cny", "cny_per_vehicle_km", "transport_work", "transport_unit", "g_per_transport_unit", "cny_per_transport_unit", "occupancy", "payload_t", "empty_ratio", "evaluation_years", "tco_cny", "currency", "currency_year", "boundary", "equal_service_baseline_id", "equal_service_annual_saving_kg", "equal_service_reference_work", "source_ids", "sources_json", "stages_json", "cost_json"]
    if result.get("analysis_basis") == "lifecycle":
        fields = ["emissions_basis", "lifecycle_total_kg", "lifecycle_g_per_vehicle_km", "lifecycle_g_per_transport_unit", "lifecycle_tco", "lifecycle_equal_service_baseline_id", "lifecycle_equal_service_saving_kg", "lifecycle_json"] + fields
    if any(r["currency"] != "CNY" for r in result["rows"]):
        fields = [f for f in fields if f not in ("annual_energy_cost_cny", "cny_per_vehicle_km", "cny_per_transport_unit", "tco_cny")]
    writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in result["rows"]:
        record = dict(row)
        if "lifecycle" in row:
            record["emissions_basis"] = "cradle_to_grave" if row["lifecycle"]["coverage"] == "complete" else row["lifecycle"]["coverage"]
            record["lifecycle_json"] = json.dumps(row["lifecycle"], ensure_ascii=False, separators=(",", ":"))
        record["display_json"] = json.dumps(row.get("display", present_row(row)), ensure_ascii=False, separators=(",", ":"))
        record["sources_json"] = [s for s in result["sources"] if s["id"] in row["source_ids"]]
        record["stages_json"] = row["stages"]
        record["cost_json"] = row["cost"]
        record["nominal_energy_per_100km"] = row["nominal_energy_per_100km"]
        record["measured_energy_per_100km"] = row["measured_energy_per_100km"]
        for key in ("energy_per_100km", "nominal_energy_per_100km", "measured_energy_per_100km", "energy_units", "source_ids", "sources_json", "stages_json", "cost_json"):
            record[key] = json.dumps(record[key], ensure_ascii=False, separators=(",", ":"))
        # Protect spreadsheet applications from formula interpretation of user text.
        record = {k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v for k, v in record.items()}
        writer.writerow(record)
    return out.getvalue()


def export_crossover(data, scenario_id, *, energy=None, reduction=1.0, manufacturing_delta=600.0, manufacturing_baseline=6000.0, vehicle_count=10, evaluation_years=5, lang="zh"):
    """Synthetic energy-saving counterfactual; other energy inputs stay unchanged."""
    validate_dataset(data)
    scenario = next((s for s in data["scenarios"] if s["id"] == scenario_id), None)
    if scenario is None:
        raise ValueError("scenario_id: 场景不存在")
    vehicle = next(v for v in data["vehicles"] if v["id"] == scenario["vehicle_id"])
    consumption = vehicle["energy_per_100km"]
    if energy is None:
        energy = "gasoline" if consumption.get("gasoline", 0) > 0 else next((key for key, value in consumption.items() if value > 0), None)
    if energy not in consumption or consumption[energy] <= 0:
        raise ValueError("energy: 请选择该车型具有非零用量的能源")
    reduction = number(reduction, "reduction", maximum=vehicle["energy_per_100km"][energy])
    years = number(evaluation_years, "evaluation_years", minimum=0.0000001)
    count = number(vehicle_count, "vehicle_count", minimum=1)
    if not count.is_integer():
        raise ValueError("vehicle_count: 必须为正整数")
    baseline = {"name": vehicle["name"], "manufacturing_kg": number(manufacturing_baseline, "manufacturing_baseline"), "energy_per_100km": copy.deepcopy(vehicle["energy_per_100km"]), "energy_units": vehicle["energy_units"]}
    improved = copy.deepcopy(baseline)
    improved["name"] += " (synthetic energy-saving counterfactual)" if scenario["currency"] == "USD" or lang == "en" else "（合成轻量化对照）" if energy == "gasoline" else "（合成能耗改进对照）"
    improved["manufacturing_kg"] += number(manufacturing_delta, "manufacturing_delta")
    improved["energy_per_100km"][energy] -= reduction
    variable_energy = any(s.get("energy_per_100km", vehicle["energy_per_100km"]) != vehicle["energy_per_100km"] for s in scenario["stages"])
    source_lookup = {s["id"]: s for s in data["sources"]}
    stages = []
    for stage in scenario["stages"]:
        factors = {}
        for key, factor in stage["factors"].items():
            source = source_lookup[factor["source_id"]]
            factors[key] = {"value": factor["value"], "unit": factor["unit"], "source": source["institution"] + ": " + source["locator"] + " (" + source["url"] + ")", "year": factor.get("year", source["year"]), "region": factor.get("region", source["region"]), "boundary": scenario["boundary"]}
            if "upstream_value" in factor:
                factors[key]["upstream_value"] = factor["upstream_value"]
            if "upstream_source" in factor:
                factors[key]["upstream_source"] = factor["upstream_source"]
        exported_stage = {"distance_km": stage["km"] * years, "factors": factors}
        if variable_energy:
            original = copy.deepcopy(stage.get("energy_per_100km", vehicle["energy_per_100km"]))
            changed = copy.deepcopy(original)
            changed[energy] = changed.get(energy, 0) * (1 - reduction / consumption[energy])
            exported_stage.update(baseline_energy_per_100km=original, improved_energy_per_100km=changed)
        stages.append(exported_stage)
    return {"schema_version": 1, "scenario_id": scenario_id + "-lightweight", "currency": scenario["currency"], "currency_year": scenario["currency_year"], "vehicle_count": int(count), "evaluation_years": years,
            "baseline": baseline, "improved": improved, "stages": stages,
            "provenance": {"vehicle_id": vehicle["id"], "source_scenario_id": scenario_id, "assumption_kind": "synthetic" if scenario["currency"] == "USD" or lang == "en" else "合成示例", "note": f"Synthetic manufacturing emissions and reduction of {reduction:g} {vehicle['energy_units'][energy]}/100 km in {energy}; other energy unchanged. Mode-specific consumption is reduced proportionally to preserve the assumed distance mix. Not an observed retrofit effect." if scenario["currency"] == "USD" or lang == "en" else "制造排放与节油幅度为用户可改的合成假设，非实车改造效果。" if energy == "gasoline" else f"制造排放与每百公里 {energy} 减少 {reduction:g} {vehicle['energy_units'][energy]} 为可改合成假设，其他能源用量不变，非实车改造效果。", "source_ids": vehicle.get("source_ids", []) + scenario.get("source_ids", []), "sources": [source_lookup[sid] for sid in dict.fromkeys(vehicle.get("source_ids", []) + scenario.get("source_ids", []) + [f["source_id"] for s in scenario["stages"] for f in s["factors"].values()])]}}


def result_svg(result):
    from html import escape
    rows = result["rows"]
    english = result.get("lang") == "en"
    us = result.get("display_units") == "us"
    lifecycle = result.get("analysis_basis") == "lifecycle"
    value = lambda row: (row.get("lifecycle_g_per_vehicle_km") if lifecycle else row["g_per_vehicle_km"]) * (KM_PER_MILE if us else 1) if (not lifecycle or row.get("lifecycle_g_per_vehicle_km") is not None) else None
    title = ("Vehicle lifecycle emissions" if lifecycle else "Vehicle operating emissions") if english else ("车辆全生命周期排放" if lifecycle else "中国车型运行排放比较")
    subtitle = (f"Sample: {len(rows)} scenarios / {result['configuration_count']} configurations; operating phase; g CO2e/" + ("mile" if us else "km")) if english else f"样本 {len(rows)} 个场景 / {result['configuration_count']} 个配置；使用阶段；g CO₂e/" + ("车英里" if us else "车公里")
    if lifecycle:
        subtitle = (f"Sample: {len(rows)} scenarios / {result['configuration_count']} configurations; lifecycle within declared scope; g CO2e/" + ("mile" if us else "km")) if english else f"样本 {len(rows)} 个场景 / {result['configuration_count']} 个配置；生命周期（声明范围）；g CO₂e/" + ("车英里" if us else "车公里")
    height = 150 + len(rows) * 52
    maxv = max((value(r) for r in rows if value(r) is not None), default=1) or 1
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}"><rect width="100%" height="100%" fill="#f5f8fd"/><g font-family="Microsoft YaHei,Arial,sans-serif" fill="#172d4f"><text x="32" y="38" font-size="24" font-weight="bold">{escape(title)}</text>', f'<text x="32" y="66" font-size="13">{escape(subtitle)}</text>']
    contexts = sorted({f'{r["year"]} {r["region"]} {r["test_cycle"]}' for r in rows})
    lines.append(f'<text x="32" y="90" font-size="12">{escape("；".join(contexts))}</text>')
    for i, r in enumerate(rows):
        y = 120 + i * 52
        color = "#db7029" if r["transport_unit"] in ("吨公里", "tonne-km") else "#245dd0"
        val = value(r)
        if val is None:
            lines.append(f'<text x="32" y="{y+18}" font-size="13">{escape(r["name"][:19])}</text><text x="310" y="{y+18}" font-size="13">{"Unavailable: incomplete inventory" if english else "缺数据：清单不完整"}</text>')
        else:
            lines.append(f'<text x="32" y="{y+18}" font-size="13">{escape(r["name"][:19])}</text><rect x="300" y="{y}" width="{max(0,val)/maxv*510:.2f}" height="25" rx="3" fill="{color}"/><text x="{310+max(0,val)/maxv*510:.2f}" y="{y+18}" font-size="13">{val:.1f}</text>')
    lines.append('</g></svg>')
    return "".join(lines)
