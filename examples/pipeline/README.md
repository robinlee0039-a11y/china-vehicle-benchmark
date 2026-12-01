# 三个仓库的离线集成验收

这个示例实际调用三个已安装的命令行程序，按顺序生成数据并校验结果：车型库场景 → 单车累计排放 → 整队措施 CSV → 两种车队预算决策。脚本使用 `python -I -m`，从当前工作目录外运行也不会误用未安装的源码。

先将三个仓库克隆到同一父目录，在一个新的 Python 3.11+ 虚拟环境中安装它们：

```bash
git clone https://github.com/robinlee0039-a11y/china-vehicle-benchmark.git
git clone https://github.com/robinlee0039-a11y/vehicle-carbon-crossover.git
git clone https://github.com/robinlee0039-a11y/abatement-budget.git
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install ./china-vehicle-benchmark ./vehicle-carbon-crossover ./abatement-budget
python china-vehicle-benchmark/examples/pipeline/run_pipeline.py --out results/pipeline
```

安装构建工具时可能联网；安装完成后这条流水线完全离线。若已在本仓库目录且三个包已安装，直接运行：

```bash
python examples/pipeline/run_pipeline.py --out results/pipeline
```

## 预期结果

所有数据为**合成示例**。共同基准为示例汽油轿车 6.5 L/100 km，轻量化对照 5.5 L/100 km，制造排放分别 6,000 和 6,600 kg CO₂e/辆，因子 2.5 kg CO₂e/L。车型场景年里程为 12,000 km，评价期 5 年，共 60,000 km。

| 阶段 | 手算及验收值 |
|---|---|
| 单车持平 | `600 ÷ ((6.5 − 5.5) × 2.5 ÷ 100) = 24,000 km` |
| 单车期末 | 基准 15,750 kg，对照 14,850 kg，净减排 900 kg |
| 整队措施 | `900 ÷ 1000 × 10 = 9 t CO₂e`，整项前期投入 7,000 元，整项全周期净成本 2,800 元 |
| 预算 12,000 元 | 轻量化 + 独立配送路线优化，整队减排 19 吨，净成本 1,600 元 |
| 至少减排 14 吨且预算 12,000 元 | 配送路线优化 + 独立公务车维护，整队减排 14 吨，全周期节省 2,100 元 |

`additional-measures.csv` 的两项措施属于不同车队，与乘用车队改造可相加。它们只是证明多文件导入和两个决策目标确实参与运行，不表示真实车队效果。

核算来源完整保留于 `benchmark-crossover.json` 的 `provenance`，并逐项比对其在 `crossover/summary.json` 的副本。整队 CSV 和优化器保留 `scenario_id` 作为来源关联，以及车辆数、评价期、币种、币值年。优化器直接接收 9 吨整项减排，不再乘车辆数。

## 生成文件

- `benchmark-crossover.json`：由车型库命令实际导出的对照输入。
- `crossover/summary.json`、`segments.csv`、`crossover.svg`：单车计算结果及输入来源。
- `fleet-measure.csv`：可直接输入优化器的整队措施。
- `budget/`、`target/`：两种模式的 JSON、CSV 和预算阶梯图。
- `verification.json`：流水线检查结果，任何数值、单位或追溯字段不符合预期都会以非零退出码结束。

仓库中的 [expected](expected) 保存完整预期输出，便于逐文件复算。其他燃油、纯电、HEV 和 PHEV 对照请使用单车工具各动力示例；这里专门验证一条与任务书手算一致的三仓数据链。
