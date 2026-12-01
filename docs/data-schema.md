# 数据字段与边界（schema_version = 1）

UTF-8 JSON 顶层为 `{schema_version:1, sources:[], vehicles:[], scenarios:[]}`。所有数量必须有限，布尔值不能代替数字。ID 在各表内唯一；缺值用 `null`，禁止用 `0` 表示未知。金额明确采用 CNY 或 USD，市场与币种匹配；年度与地区来自场景，不据文件目录推断车型年款。

## sources：来源表

| 字段 | 含义 |
| --- | --- |
| id | 来源唯一 ID |
| institution | 发布机构或“项目维护者（合成演示）” |
| url | 官方原始 URL；无外部来源的合成数据用 `about:blank` |
| locator | 页码、表名、列名、行名；必须能定位事实 |
| year | 来源年份；未知或目录年份时明确写文本说明 |
| region | 来源适用地域 |
| unit | 原始计量单位 |
| boundary | 原始统计、测试或排放范围 |
| reuse | 公开使用条件；不明时保留原入口，不分发原文 |

## vehicles：车型配置表

| 字段 | 含义 |
| --- | --- |
| id、name、original_name | 配置 ID、显示名、原始车型名；合成名称需明确“示例” |
| model_year | 年款数字或 null；不使用来源目录年份补足年款 |
| category | 乘用车 / 商用车；运营用途不改变类别 |
| subtype | 商用车下货车 / 客车；乘用车可为 null |
| body | 轿车、SUV、MPV、载货车、牵引车、客车 |
| mass_class、structure | 分别保留来源质量级别和结构；如“重卡”与“半挂牵引车” |
| gross_mass_kg | 最大允许总质量 kg，未知 null，不代替实际载重 |
| classification_standard、classification_status | 分类标准版本、依据状态，缺依据写待核实 |
| powertrain | 汽油、柴油、纯电、油电混动 HEV、插电混动 PHEV 等 |
| energy_per_100km | 能源字典，如 `{gasoline:2.6,electricity:7.7}`；PHEV 各能源同时保留 |
| energy_units | gasoline/diesel 为 L，electricity 为 kWh，hydrogen/natural_gas 为 kg |
| consumption_basis | 标称 / 实测 / 合成 |
| test_cycle | WLTC、CLTC 或实际运行工况；不得混填 |
| energy_kind | 公开实值 / 用户输入 / 合成示例 |
| source_ids | 关联来源 ID |

同一配置可以有多个运行场景；场景计数与配置去重计数分别报告。标称、实测值分别输出，车辆表标称值不会被场景实测能耗覆盖。

## scenarios：运行与成本表

| 字段 | 含义 |
| --- | --- |
| id、vehicle_id | 场景 ID、关联配置 ID |
| use、year、region | 家庭出行、网约运营、城市配送、城际/干线货运、客运等，以及场景年份、地区 |
| annual_km | 单车年总里程 km，>0，包含空驶 |
| occupancy | 客运平均实际乘员，人；缺数据 null |
| payload_t | 载货时实际平均吨数，不是额定载重；缺数据 null |
| empty_ratio | 空驶里程/总里程，0–1；仅货运分母使用 |
| currency、currency_year | CNY/USD 与统一币值年 |
| evaluation_years | 评价年数，>0 |
| cost | `{purchase,maintenance_per_year,residual}`，单位 CNY；可缺值 null |
| energy_kind、price_kind、factor_kind | 各自公开实值 / 用户输入 / 合成示例 |
| consumption_basis、test_cycle | 可选场景覆盖，实测路段应写实测与对应工况 |
| boundary | 场景使用阶段核算范围，跨场景须统一后比较 |
| source_ids、assumption_note | 关联来源及假设说明 |
| stages | 一个或多个阶段：`{name,km,energy_per_100km?,factors,prices}` |

阶段 `km` 之和必须等于 `annual_km`。阶段未给能耗时用配置能耗；给出时按该阶段实际用量计算。每个非零能源必须有 `factors[energy]={value,unit,source_id}`，因子单位严格为 `kg CO2e/L`、`kg CO2e/kWh` 或 `kg CO2e/kg`，分母必须匹配。价格为元/能源单位，可以缺值。电力因子在不同年份、地域、核算边界间不可盲目合并。

## 结果字段

`annual_emissions_kg`：kg CO₂e/辆·年；`g_per_vehicle_km`：g CO₂e/车公里；`annual_energy_cost_cny`：元/辆·年；`cny_per_vehicle_km`：元/车公里。`transport_work` 对应 `transport_unit` 的人公里或吨公里；`g_per_transport_unit`、`cny_per_transport_unit` 保留这个分母。`tco_cny` 为给定 `evaluation_years` 下的未折现金额。

`nominal_energy_per_100km`、`measured_energy_per_100km` 分开保存；`energy_per_100km` 是有效阶段加权运行能耗。CSV 的 `stages_json`、`cost_json`、`sources_json` 带有效能耗、价格、因子、成本与完整来源。缺失值在 JSON 为 null，CSV 空白。`equal_service_baseline_id` 是同地区/年份/工况/边界/客货口径组内首个选择场景，`equal_service_reference_work` 明确服务量分母。

样本图每组显示数量、地区、年份、工况、边界。默认不使用样本频次代表保有量或销量，也不输出全国估计。若另行估计总体潜力，应使用同年同地区保有量 × 适用比例 × 单车年净减排，并提供保有量来源。

## 跨项目对照 JSON

`crossover` 命令导出 schema_version、scenario_id、currency、currency_year、vehicle_count、evaluation_years；baseline/improved 各含 name、manufacturing_kg、energy_per_100km、energy_units；stages 含 distance_km、每能源因子的 value/unit/source/year/region/boundary。provenance 保留原场景、车型、假设及完整来源对象。

快捷对照适用于燃油、纯电、HEV、PHEV。`energy` 指定要减少的能源；未给时优先非零汽油，否则首个非零能源。`reduction` 的单位为所选能源的原单位/100 km，范围 0 至基准能源用量；其余能源不变。制造基准 6000 kg、制造增排 600 kg 与默认节约量 1 都是可改合成输入，不能用作跨动力制造排放事实。分阶段能耗不同的场景保留逐阶段能耗，所选能源按比例减少并保持其他能源和零值模式。能源因子可随阶段变化。


0.2.0 美国单位、通用成本字段和本地 API 详见 [English field reference](data-schema.en.md)。USD 行不包含 CNY 命名的兼容字段。
