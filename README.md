# 中国车型减碳与经济性分析

[English / United States](README.en.md) · 0.2.0 支持独立切换界面语言与市场。美国版使用 USD、英里、USgal 与实际短吨载荷，内部及跨项目交换保持 SI；不进行隐式汇率换算。

```bash
python -m china_vehicle_benchmark serve --lang en --market US
```

一个可离线运行的中文研究台，用相同运输任务比较车辆使用阶段排放、能源费和总拥有成本。原生 Python 计算、浏览器交互，没有运行时第三方依赖、CDN 或遥测。

![从演示数据生成的运行排放比较](examples/comparison.svg)

## 安装与打开看板

需要 Python 3.11 或更新版本。直接从源码运行演示，无须联网安装：

```bash
python -m china_vehicle_benchmark serve
```

在浏览器打开 `http://127.0.0.1:8765`。服务仅监听本机。先选 2–4 个场景，按车类、车身/质量级别、用途、地区、年份、动力和工况筛选，再调整价格、年里程、乘员或载荷。可以切换每车公里、每人公里、每吨公里或单车每年，下载带来源和有效条件的 CSV、SVG。

作为命令行工具安装：

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux: source .venv/bin/activate
python -m pip install .
china-vehicle-benchmark serve --port 8765
```

构建时需要 setuptools；运行时只用 Python 标准库。已经下载源码后，源码演示与测试均可完全离线运行。

## 全生命周期分析（0.3）

看板新增“全生命周期”视图，覆盖材料、装配、初始电池、交付、全燃料链、维护、更换、报废与回收抵扣。可调整寿命、逐项清单、能源上游边界和更换事件，查看分阶段排放、来源覆盖、缺项及全寿命 TCO。原“运行阶段”口径保留。

所有随仓新增生命周期数字均为合成场景假设，包括奥迪及 EPA 实车；不代表官方 LCA、ISO 核证或 GREET 计算结果。未知清单项不会补零；总量显示不可用，并列已知部分与缺项。完整只指已声明范围内完整，排除过程仍然显示。

```bash
python -m china_vehicle_benchmark compare --analysis-basis lifecycle --scenario sedan-home --scenario electric-sedan-home --scenario phev-sedan-home --out results/lifecycle
python -m china_vehicle_benchmark crossover --analysis-basis lifecycle --scenario sedan-home --vehicle-count 10 --out results/lifecycle/crossover.json
```

默认生命周期为可编辑的 15 年；导出使用相同寿命评价期。年度阶段逐年重复，部件更换保持显式里程，报废与回收只在寿命终点应用。详见 [生命周期清单规范](docs/lifecycle-data-schema.md)、[方法与来源范围](docs/lifecycle-methodology.md) 和 [三工具生命周期流水线](examples/lifecycle-pipeline/README.md)（[可移植执行脚本](examples/lifecycle-pipeline/run_pipeline.py)）。

## 当前实际覆盖

随仓数据共 **34 个车型配置、35 个运行场景**，包括：

| 分类 | 燃油 | 纯电 BEV | 油电混动 HEV | 插电混动 PHEV |
| --- | --- | --- | --- | --- |
| 家用轿车、SUV、MPV | 每类 1 个 | 每类 1 个 | 每类 1 个 | 每类 1 个 |
| 轻卡、中卡、重型载货车、重型半挂牵引车、商用客车 | 每类 1 个 | 每类 1 个 | 每类 1 个 | 每类 1 个 |

上述 **32 个配置均为合成方法演示**，含商用混动车的假想对照，不能作为在售车型名录或市场结论。同一汽油轿车另设家庭、网约两个场景，保持一个配置 ID。PHEV 同时记录燃料 L/100 km 和电力 kWh/100 km；HEV 只记录外部输入燃料，不把内部回收电量当作外购电力。

另有 **2 个中国市场实车型配置的公开标称事实**：一汽奥迪官方折页中，新奥迪 A3 Sportback 35 TFSI 飞驰悦享型 **5.87 L/100 km**、飞驰尊享型 **6.04 L/100 km**（均为 WLTC）；两列最大允许总重量均 **1870 kg**。定位见 [官方车型折页](https://www.audi.cn/content/dam/OneWeb/faw_vw/pdf/2025/A3_Sportback_%E8%BD%A6%E5%9E%8B%E6%8A%98%E9%A1%B5.pdf) 第 1 页底部装备价格表对应列与行。仅官网目录含 2025，年款未确认，所以 `model_year=null`。访问日期 2026-12-01。

这两款车的场景年份、地区、里程、乘员、油价以及汽油因子属于用户输入或合成假设，**排放计算结果不是实测排放**；未获得可靠全周期成本，所以 TCO 显示“缺数据”。当前无真实电动车或混动车能耗配置、无全国保有量、无实测运营数据。分类字段保留标准版本与“待核实”，不据示例质量推断公告等级。图表展示样本分布，不外推中国车队整体潜力。

## 离线命令行演示

```bash
python -m china_vehicle_benchmark compare --scenario sedan-home --scenario electric-sedan-home --scenario phev-sedan-home --out results
python -m china_vehicle_benchmark compare --scenario heavy-truck-work --out results/freight
python -m china_vehicle_benchmark compare --scenario audi-a3-enjoy-home --scenario audi-a3-premium-home --out results/public-a3
python -m china_vehicle_benchmark validate examples/dataset-template.json
python -m unittest discover -s tests -v
```

输出 `comparison.json`、`comparison.csv`、`comparison.svg`。字段带单位；CSV 包含有效阶段能耗、因子、价格、成本项和来源对象，便于复核。结果图由相同数据程序生成；`examples/expected-comparison.json` 是默认三场景的预期输出。

## 与另外两个项目交换

```bash
python -m china_vehicle_benchmark crossover --scenario sedan-home --vehicle-count 10 --evaluation-years 5 --reduction 1 --manufacturing-delta 600 --out results/crossover.json
```

导出的合成轻量化对照包含场景 ID、车型 ID、车数、评价期、币种和完整来源，可直接交给 `vehicle-carbon-crossover`。默认输入为 6.5→5.5 L/100 km，制造排放 6000→6600 kg CO₂e/辆，60000 km、因子 2.5 kg CO₂e/L；预期持平里程 24000 km，期末每辆净减排 900 kg。10 辆车应换算为 **9 t CO₂e**，再配上整项车队投资与全周期净成本导入 `abatement-budget`。

对照制造排放、节油或节电幅度不来自上述奥迪折页。看板可明确选择基准场景和改进能源，燃油、纯电、HEV、PHEV 均可导出。每次只减少所选能源，其余能源保持不变；节约量使用原单位 L、kWh 或 kg / 100 km，不能直接跨能源套用同一节省率。默认优先汽油，否则选第一个非零能源，`--energy` 可指定：

```bash
python -m china_vehicle_benchmark crossover --scenario electric-sedan-home --energy electricity --reduction 2 --out results/bev-crossover.json
python -m china_vehicle_benchmark crossover --scenario heavy-truck-work --energy diesel --reduction 3 --out results/diesel-crossover.json
python -m china_vehicle_benchmark crossover --scenario phev-sedan-home --energy electricity --reduction 1.2 --out results/phev-crossover.json
```

看板导出使用基准原始场景条件；研究条件区域临时改动只影响比较表。需要将改动带入对照时，请先保存到本地数据文件。各动力的制造排放基准 6000 kg 与制造增排 600 kg 都只是可编辑的合成假设，不代表不同动力真实制造排放。

## 计算口径

- 年使用排放 = Σ阶段里程 / 100 × Σ能源百公里用量 × 对应因子。空驶里程包含在排放中。不同能源保持原单位，跨能源仅用 g CO₂e/车公里或元/公里比较。
- 年客运周转量 = 年里程 × 平均实际乘员；年货运周转量 = 年里程 × (1 − 空驶比例) × 载货时实际吨数。分母为零或缺数据时，仅相应服务指标为空。
- 改年里程保留各阶段里程占比。标称能耗、实测能耗分别列示；合成运行能耗不伪装为两者。不同地区、年份、工况和核算边界分组展示。
- 同服务量减排 = (基准强度 − 备选强度) × 基准年运输服务量。客货分别计算，组内首个场景为基准；不同上下文不混用。
- 未折现 TCO = 购置 + 评价年数 × (年能源费 + 年维护) − 期末残值。金额需使用同币值年。缺购置、价格、维护或残值时，不补零；仅相应成本指标为空。

运行阶段默认口径不含制造排放、充电设施、融资、税补、折现、车辆更新、能源价格未来变化或载荷影响能耗的物理模型。载荷调整只改变服务量分母；需要考虑载重能耗变化时，应同时替换阶段能耗。

## 替换本地数据

从 `examples/dataset-template.json` 修改，运行 `validate`，通过界面“导入本地 JSON”加载，或 `serve --data your-data.json`。文件仅发送给本机服务，不上传外站。数据结构和返回字段见 [字段规范](docs/data-schema.md)。可用 `python examples/generate_demo.py` 重建示例数据。

## 许可与贡献

代码采用 [MIT](LICENSE)。原创合成数据以 CC0-1.0 提供。奥迪来源资料版权归原权利人；本仓库仅记录少量公开事实与官方入口，不分发原 PDF，不将第三方资料置于 MIT。导入数据的使用条件保存在 `sources[].reuse`。

欢迎提交带官方原始链接、表项定位、数据年份、工况、边界和再使用条件的数据修正。新增实车记录应补齐来源并添加验收测试；不要用品牌车型名包装合成数据。

## 一次复现三个项目的数据链

将另外两个项目与本项目安装到同一个 Python 环境后，可运行完整离线验收：

```bash
python examples/pipeline/run_pipeline.py --out results/pipeline
```

脚本实际调用三个已安装的 CLI，验证车型场景导出、24,000 km 持平、900 kg/辆转换为 10 辆车的 9 吨减排，再分别求解预算和减排目标。它同时核对来源关联、车辆数、5 年评价期、人民币及 2025 币值年，任何不一致都会非零退出。[安装步骤、手算结果与完整预期输出](examples/pipeline/README.md) 均随仓提供。
