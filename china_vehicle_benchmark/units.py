"""Exact international conversions; currencies are never converted implicitly."""

import copy
import math

KM_PER_MILE = 1.609344
L_PER_US_GALLON = 3.785411784
TONNES_PER_SHORT_TON = 0.90718474


def energy_to_us(amount, energy):
    return amount * KM_PER_MILE / (L_PER_US_GALLON if energy in ("gasoline", "diesel") else 1)


def energy_from_us(amount, energy):
    return amount / KM_PER_MILE * (L_PER_US_GALLON if energy in ("gasoline", "diesel") else 1)


def present_row(row, units="metric"):
    """Keep canonical quantities intact and attach explicitly named display units."""
    us = units == "us"
    freight = row["transport_unit"] in ("吨公里", "tonne-km")
    work_factor = KM_PER_MILE * (TONNES_PER_SHORT_TON if freight else 1) if us else 1
    distance_factor = KM_PER_MILE if us else 1
    energy = {e: energy_to_us(v, e) if us else v for e, v in row["energy_per_100km"].items()}
    return {
        "units": units, "distance_unit": "mi" if us else "km", "currency": row["currency"],
        "annual_distance": row["annual_km"] / distance_factor,
        "g_per_vehicle_distance": row["g_per_vehicle_km"] * distance_factor,
        "cost_per_vehicle_distance": row["cost_per_vehicle_km"] * distance_factor if row["cost_per_vehicle_km"] is not None else None,
        "energy_per_100_distance": energy,
        "energy_units": {e: "USgal" if us and u == "L" else u for e, u in row["energy_units"].items()},
        "gasoline_mpg": 100 / energy["gasoline"] if us and energy.get("gasoline", 0) > 0 else None,
        "diesel_mpg": 100 / energy["diesel"] if us and energy.get("diesel", 0) > 0 else None,
        "payload": row["payload_t"] / TONNES_PER_SHORT_TON if us and row["payload_t"] is not None else row["payload_t"],
        "payload_unit": "US short ton" if us else "metric tonne",
        "transport_work": row["transport_work"] / work_factor if row["transport_work"] is not None else None,
        "transport_unit": ("short-ton-mile" if freight else "passenger-mile") if us else ("tonne-km" if freight else "passenger-km"),
        "g_per_transport_unit": row["g_per_transport_unit"] * work_factor if row["g_per_transport_unit"] is not None else None,
        "cost_per_transport_unit": row["cost_per_transport_unit"] * work_factor if row["cost_per_transport_unit"] is not None else None,
    }


def overrides_from_display(overrides, units="metric"):
    if not isinstance(overrides, dict):
        raise ValueError("overrides: expected an object keyed by scenario ID")
    result = copy.deepcopy(overrides)
    if units != "us":
        return result
    def native_number(value, path):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError(path + ": expected a finite nonnegative number")
        return value
    for sid, values in result.items():
        if not isinstance(values, dict) or not isinstance(values.get("prices", {}), dict):
            raise ValueError("overrides." + sid + ": expected an object with a prices object")
        if "annual_distance" in values:
            values["annual_km"] = native_number(values.pop("annual_distance"), "overrides." + sid + ".annual_distance") * KM_PER_MILE
        if "payload" in values:
            values["payload_t"] = native_number(values.pop("payload"), "overrides." + sid + ".payload") * TONNES_PER_SHORT_TON
        if "lifetime_distance" in values:
            values["lifetime_km"] = native_number(values.pop("lifetime_distance"), "overrides." + sid + ".lifetime_distance") * KM_PER_MILE
        for energy in ("gasoline", "diesel"):
            if energy in values.get("prices", {}):
                values["prices"][energy] = native_number(values["prices"][energy], "overrides." + sid + ".prices." + energy) / L_PER_US_GALLON
    return result


def localize_error(message, lang="zh"):
    if lang != "en":
        return message
    translations = {
        "应为对象，prices 也应为对象": "expected an object; prices must also be an object", "应为有限数字": "must be a finite number", "超出允许范围": "outside the allowed range", "缺少文本": "text is required",
        "必须为 1": "must be integer 1", "必须为数组": "must be an array", "应为对象": "must be an object",
        "重复 ID": "duplicate ID", "缺少来源信息": "source metadata is required", "配置 ID 重复": "duplicate configuration ID",
        "只接受乘用车或商用车": "expected passenger or commercial vehicle", "未知数据性质": "unknown data provenance kind",
        "必须为标称、实测或合成": "expected nominal, measured, or synthetic", "缺少能源用量": "energy consumption is required",
        "应为来源 ID 数组": "expected an array of source IDs", "能源单位不匹配": "energy unit mismatch", "来源不存在": "source not found",
        "场景 ID 重复": "duplicate scenario ID", "不存在的配置": "configuration not found", "仅接受 CNY 或 USD": "only CNY or USD supported",
        "至少一个行驶阶段": "at least one driving stage required", "缺少有效来源": "valid source required", "必须为非空对象": "must be a nonempty object",
        "阶段能源未在车型配置定义": "stage energy not defined by vehicle", "缺少非零能耗的因子": "factor required for nonzero energy consumption",
        "因子分母不匹配": "factor denominator mismatch", "分阶段里程之和必须等于 annual_km": "stage distances must sum to annual_km",
        "应为场景 ID 到覆盖条件的对象": "expected an object keyed by scenario ID", "应为字符串数组": "expected an array of strings",
        "不能重复": "duplicates are not allowed", "包含不存在的场景": "scenario not found", "场景不存在": "scenario not found",
        "请选择该车型具有非零用量的能源": "select a nonzero energy used by this vehicle", "必须为正整数": "must be a positive integer",
        "阶段能耗不同：请先建立统一能耗的对照场景再导出": "stage-specific energy differs; create an explicit fixed-consumption counterfactual before export",
        "每次请选择 1 至 4 个运行场景": "select one to four operating scenarios", "仅接受本机来源": "only loopback origins are accepted",
        "请使用 application/json": "use application/json", "数据大小须在 1 至 4,000,000 字节之间": "payload must contain 1 to 4,000,000 bytes",
        "页面不存在": "page not found", "接口不存在": "endpoint not found", "应在 1 至 65535 范围": "must be between 1 and 65535",
        "场景市场与币种不匹配": "scenario market and currency do not match",
    }
    for source, target in sorted(translations.items(), key=lambda pair: -len(pair[0])):
        message = message.replace(source, target)
    return message
