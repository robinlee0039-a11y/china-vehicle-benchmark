# 全生命周期清单与交换（0.3）

本工具是参数化温室气体清单计算器，不是 ISO 认证、独立核证或 GREET 模型运行。方法范围与公开参考见 [生命周期方法说明](lifecycle-methodology.md)；完整字段解释见 [英文清单规范](lifecycle-data-schema.en.md)。

看板可分别选择“运行阶段”和“全生命周期”。后者覆盖原材料获取加工、整车制造装配、初始电池、交付运输、全燃料链、维护、更换、报废处理与回收抵扣。所有随仓新增生命周期数值均为原创合成场景，包括奥迪和 EPA 实车配置；公开能耗事实与这些假设分开保存。默认寿命为可编辑的 15 年，里程为场景年里程乘以寿命；不将车型公开能耗资料称为官方实车 LCA。

```bash
python -m china_vehicle_benchmark compare --analysis-basis lifecycle --scenario sedan-home --scenario electric-sedan-home --scenario phev-sedan-home --out results/lifecycle
python -m china_vehicle_benchmark crossover --analysis-basis lifecycle --scenario sedan-home --energy gasoline --reduction 1 --vehicle-count 10 --out results/lifecycle/crossover.json
```

`--lifetime-years`、`--lifetime-km` 可覆盖寿命，命令行仍采用 km 等 SI 单位。美国看板以英里、USgal、实际短吨输入与显示，计算和交换仍使用 km、L、kg 与公吨。碳排放不作财务折现。

每个运行场景可带 `lifecycle` 对象。各排放项采用 `{value,source,kind,year,region}`：非负有限值、非空来源与地区、synthetic/user/public 性质及整数年份。缺少必需项时总量为 null，列出确切缺项与“已知部分小计”；不得把未知填零。真实零值也必须明确提供来源。

清单字段为 `schema_version=1`、`boundary_id`、`lifetime_km`、`lifetime_years`、`energy_factor_scope`；`production` 下含 `materials_kg`、`assembly_kg`、`battery_kg`；另有 `distribution_kg`、`maintenance_kg_per_km`、`replacement_events`、`end_of_life`、`excluded_processes` 与 `maintenance_cost_includes_replacements`。初始电池与替换电池分开；生产三项之和只计一次。导出的制造标量必须等于生产分项之和；对照制造增排同步加入对应生产清单。

能源边界 `well_to_wheel` 表示因子已含能源上游与车辆运行，仅用一次，禁止再附 `upstream_value`。`split` 表示现有 `value` 仅为运行，每种非零能源必须另填同分母的非负 `upstream_value` 与 `upstream_source`。能源合计与运行/上游明细不能重复求和。`lifecycle.energy_factors` 可按原阶段索引与能源覆盖因子，保持运行阶段原数据不变；面板修改标记为用户输入，导入文件保留完整来源。随仓生命周期场景明确把演示因子解释为合成 WTW 假设，不能当作已核实实车全燃料链实值。

更换事件含唯一 `id`、严格大于零的 `distance_km`、`category`、有来源的 `emissions_kg` 与 `cost`。事件在发生里程计入；更换排放包含旧部件处置，最终报废不再重复处置该旧部件。改变寿命不会移动事件；未到达事件明确列出并不计排放或成本。年度路段/模式按原顺序逐年重复，PHEV 的充电耗尽/充电维持模式不拉伸成多年连续区块。

报废处理和回收抵扣只在严格等于声明寿命的终点发生，较短观察期不应用。`cutoff` 要求有来源的零回收抵扣；`avoided_burden` 将显式正抵扣量在终点减一次。抵扣在图表中以负值显示。

全寿命 TCO 为购置、全寿命能源、年度维护乘寿命、减残值，再加已发生且未包含在维护费中的更换成本。成本标志为 true 时不重复加更换成本；false 且缺少已发生更换成本时 TCO 不可用，碳清单仍可完整。碳回收抵扣不是货币残值。

生命周期强度使用全寿命里程、人公里或实际吨公里。减排比较要求市场、币值年、年份地区工况、边界 ID、分摊法、能源范围、排除过程集合及寿命年数一致，统一到基准的全寿命运输服务量。完整只指“在声明范围内完整”；排除过程始终显示，不声称覆盖所有可能环境影响或具有认证。清单不完整或观察期短于寿命的结果不得导成完整 cradle-to-grave 车队措施。

API 在 `/api/calculate`、`/api/crossover` 中加入 `analysis_basis:'lifecycle'`。比较覆盖项按场景 ID 传入寿命和编辑清单，导出覆盖项为单个场景对象。结果保留 `lifecycle_breakdown_kg`、完整性、缺项、来源覆盖、未到达事件、TCO 缺项和原清单。CSV 的 `lifecycle_json` 保留这些信息。完整交换含双方清单、源信息、重复年度阶段、车数、币种、币值年与一致评价期，后续车队优化仍以整项公吨减排量计算。
