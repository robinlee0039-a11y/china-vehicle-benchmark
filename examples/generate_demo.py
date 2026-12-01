"""Rebuild the bundled sample dataset. All non-source observations are synthetic."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC = {"id": "synthetic-method", "institution": "项目维护者（合成演示）", "url": "about:blank", "locator": "examples/generate_demo.py：演示参数；并非公开统计或实测", "year": 2025, "region": "中国示例地区", "unit": "kg CO2e/L、kg CO2e/kWh、CNY、km、人、t", "boundary": "使用阶段；燃料假定因子与电力假定因子仅用于方法演示", "reuse": "本项目原创合成数据，CC0-1.0"}
AUDI = {"id": "audi-a3-brochure", "institution": "一汽奥迪官网", "url": "https://www.audi.cn/content/dam/OneWeb/faw_vw/pdf/2025/A3_Sportback_%E8%BD%A6%E5%9E%8B%E6%8A%98%E9%A1%B5.pdf", "locator": "第 1 页底部装备价格表；新奥迪 A3 Sportback 35 TFSI；飞驰悦享型/飞驰尊享型两列；WLTC 燃料消耗量及最大允许总重量两行", "year": "官网目录 2025；车型年款待核实；访问 2026-12-01", "region": "中国市场", "unit": "L/100 km、kg", "boundary": "厂商标称 WLTC 油耗及最大允许总质量；不含制造排放或真实道路运营实测", "reuse": "原始资料版权归原权利人；未确认再分发许可，本仓库仅保存少量事实数值和官方入口，不分发原 PDF"}
DATA = {"schema_version": 1, "title": "中国车型方法演示与奥迪 A3 公开标称值小样本", "sources": [SYNTHETIC, AUDI], "vehicles": [], "scenarios": []}


def add(vid, name, category, subtype, body, mass_class, powertrain, energy, amount, annual, occupancy=None, payload=None, empty=0, gross=None, purchase=100000, maintenance=2500, residual=25000):
    unit = "kWh" if energy == "electricity" else "L"
    vehicle = {"id": vid, "name": name, "original_name": name, "model_year": 2025, "category": category, "subtype": subtype, "body": body, "mass_class": mass_class, "structure": "半挂牵引车" if vid == "tractor" else "普通载货" if subtype == "货车" else body, "powertrain": powertrain, "gross_mass_kg": gross, "classification_standard": "演示分类字段；参考 GB/T 3730.1—2022、GA 802—2019 术语，未作车型公告认定", "classification_status": "合成示例；实际规格待核实", "energy_per_100km": {energy: amount}, "energy_units": {energy: unit}, "energy_kind": "合成示例", "consumption_basis": "合成", "test_cycle": "合成统一运行工况", "source_ids": ["synthetic-method"]}
    factor = .55 if energy == "electricity" else 3 if energy == "diesel" else 2.5
    price = .8 if energy == "electricity" else 7.5 if energy == "diesel" else 8
    scenario = {"id": vid + "-home" if category == "乘用车" else vid + "-work", "vehicle_id": vid, "region": "中国示例地区", "year": 2025, "currency": "CNY", "currency_year": 2025, "use": "家庭出行" if category == "乘用车" else "城市配送" if vid == "light-truck" else "城际货运" if vid == "medium-truck" else "干线货运" if subtype == "货车" else "客运服务", "annual_km": annual, "occupancy": occupancy, "payload_t": payload, "empty_ratio": empty, "evaluation_years": 5, "energy_kind": "合成示例", "price_kind": "合成示例", "factor_kind": "合成示例", "boundary": "使用阶段（合成统一核算边界）", "cost": {"purchase": purchase, "maintenance_per_year": maintenance, "residual": residual}, "stages": [{"name": "全年运行", "km": annual, "factors": {energy: {"value": factor, "unit": "kg CO2e/" + unit, "source_id": "synthetic-method"}}, "prices": {energy: price}}], "source_ids": ["synthetic-method"]}
    DATA["vehicles"].append(vehicle)
    DATA["scenarios"].append(scenario)
    return vehicle, scenario


add("sedan", "示例汽油轿车", "乘用车", None, "轿车", None, "汽油", "gasoline", 6.5, 12000, occupancy=1.5)
add("electric-sedan", "示例纯电轿车", "乘用车", None, "轿车", None, "纯电", "electricity", 14, 12000, occupancy=1.5, purchase=120000)
add("suv", "示例家用 SUV", "乘用车", None, "SUV", None, "汽油", "gasoline", 8, 15000, occupancy=2, purchase=160000, residual=40000)
add("electric-suv", "示例纯电 SUV", "乘用车", None, "SUV", None, "纯电", "electricity", 18, 15000, occupancy=2, purchase=180000, residual=40000)
add("mpv", "示例家用 MPV", "乘用车", None, "MPV", None, "汽油", "gasoline", 9, 18000, occupancy=3, purchase=220000, residual=60000)
add("light-truck", "示例城市配送轻卡", "商用车", "货车", "载货车", "轻卡", "纯电", "electricity", 38, 50000, payload=2, empty=.2, gross=4495, purchase=180000, maintenance=5000, residual=45000)
add("medium-truck", "示例城际中卡", "商用车", "货车", "载货车", "中卡", "柴油", "diesel", 18, 70000, payload=6, empty=.2, gross=11990, purchase=230000, maintenance=12000, residual=50000)
add("heavy-truck", "示例重型载货车", "商用车", "货车", "载货车", "重卡", "柴油", "diesel", 30, 100000, payload=10, empty=.25, gross=25000, purchase=350000, maintenance=18000, residual=70000)
add("tractor", "示例重型半挂牵引车", "商用车", "货车", "牵引车", "重卡", "柴油", "diesel", 35, 140000, payload=25, empty=.15, gross=49000, purchase=430000, maintenance=22000, residual=90000)
add("bus", "示例商用客车", "商用车", "客车", "客车", None, "纯电", "electricity", 75, 60000, occupancy=25, gross=18000, purchase=800000, maintenance=15000, residual=160000)
# Four transparent, hypothetical powertrain variants for each of eight classes.
# The two previously supplied sedan/SUV variants are reused; no market claim.
import copy
for base_id, fuel_use, bev_use in (("sedan", 6.5, 14), ("suv", 8, 18), ("mpv", 9, 22), ("light-truck", 11, 38), ("medium-truck", 18, 65), ("heavy-truck", 30, 115), ("tractor", 35, 145), ("bus", 28, 75)):
    base_v = next(v for v in DATA["vehicles"] if v["id"] == base_id)
    base_s = next(s for s in DATA["scenarios"] if s["vehicle_id"] == base_id)
    fuel = "diesel" if base_v["category"] == "商用车" else "gasoline"
    label = {"sedan": "轿车", "suv": "SUV", "mpv": "MPV", "light-truck": "轻卡", "medium-truck": "中卡", "heavy-truck": "重型载货车", "tractor": "重型半挂牵引车", "bus": "商用客车"}[base_id]
    existing_bev = base_id in ("light-truck", "bus") or base_id in ("sedan", "suv")
    options = []
    if base_v["powertrain"] == "纯电":
        options.append(("ice-" + base_id, "柴油", {fuel: fuel_use}))
    elif not existing_bev:
        options.append(("electric-" + base_id, "纯电", {"electricity": bev_use}))
    options += [("hev-" + base_id, "油电混动 HEV", {fuel: round(fuel_use * .8, 3)}), ("phev-" + base_id, "插电混动 PHEV", {fuel: round(fuel_use * .4, 3), "electricity": round(bev_use * .55, 3)})]
    for vid, power, consumption in options:
        v, s = copy.deepcopy(base_v), copy.deepcopy(base_s)
        v.update(id=vid, name="示例" + label + " · " + power, original_name="假想动力对照（非在售车型）", powertrain=power, energy_per_100km=consumption, energy_units={e: "kWh" if e == "electricity" else "L" for e in consumption})
        s.update(id=vid + ("-home" if v["category"] == "乘用车" else "-work"), vehicle_id=vid, assumption_note="跨动力参数均为假想方法演示，非在售车型、不代表实车改造效果。")
        s["stages"][0]["factors"] = {e: {"value": .55 if e == "electricity" else 3 if e == "diesel" else 2.5, "unit": "kg CO2e/" + v["energy_units"][e], "source_id": "synthetic-method"} for e in consumption}
        s["stages"][0]["prices"] = {e: .8 if e == "electricity" else 7.5 if e == "diesel" else 8 for e in consumption}
        DATA["vehicles"].append(v)
        DATA["scenarios"].append(s)
ride = json.loads(json.dumps(DATA["scenarios"][0]))
ride.update(id="sedan-ridehail", use="网约运营", annual_km=60000, occupancy=1.2)
ride["stages"][0]["km"] = 60000
DATA["scenarios"].append(ride)

for vid, name, amount in (("audi-a3-enjoy", "新奥迪 A3 Sportback 35 TFSI 飞驰悦享型", 5.87), ("audi-a3-premium", "新奥迪 A3 Sportback 35 TFSI 飞驰尊享型", 6.04)):
    vehicle, scenario = add(vid, name, "乘用车", None, "轿车", None, "汽油", "gasoline", amount, 12000, occupancy=1.5, gross=1870, purchase=None, maintenance=None, residual=None)
    vehicle.update(model_year=None, model_year_note="官网目录为 2025，原资料车型年款未核实", energy_kind="公开实值", consumption_basis="标称", test_cycle="WLTC", source_ids=["audi-a3-brochure"], classification_status="乘用车及车身为研究分类，具体标准对应关系待核实")
    scenario.update(region="中国市场（假定运行地区）", energy_kind="公开实值", price_kind="用户输入", factor_kind="合成示例", boundary="使用阶段（假定汽油因子 2.5 kg CO2e/L；非实测排放）", source_ids=["audi-a3-brochure", "synthetic-method"], assumption_note="2025 年、12000 km/年、1.5 人及 8 元/L 均为演示运行条件；不代表该车型实际使用记录")

from lifecycle_demo import attach_lifecycle
attach_lifecycle(DATA)
text = json.dumps(DATA, ensure_ascii=False, indent=2) + "\n"
(ROOT / "china_vehicle_benchmark/data/demo.json").write_text(text, encoding="utf-8")
(ROOT / "examples/dataset-template.json").write_text(text, encoding="utf-8")
print("Generated", len(DATA["vehicles"]), "configurations /", len(DATA["scenarios"]), "scenarios")
