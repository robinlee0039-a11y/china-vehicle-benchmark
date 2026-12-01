# 全生命周期三项目联动 / Complete lifetime integration

在同一个 Python 3.11+ 环境安装三个开源项目后运行：

Install all three projects in one Python 3.11+ environment, then run:

```sh
python examples/lifecycle-pipeline/run_pipeline.py --out results/lifecycle-pipeline
```

脚本实际调用三个已安装的 CLI：看板导出完整寿命场景 → 单车分阶段核算并导出整车队 CSV → 预算与目标优化。中国案例采用中文、CNY 2025，美国案例采用英文、USD 2024；两者均为 15 年、10 辆车。寿命内累计碳减排分别为每辆 3,900 kg 和 8,090.4576 kg CO2e，整车队分别为 39 t 和 80.904576 t CO2e。成本直接输入整车队全期金额，不会再次乘车辆数。

The script runs the installed dashboard, crossover and optimizer CLIs in isolated subprocesses. It verifies production accounting, phase totals, complete lifetime coverage, source provenance, currency, evaluation years and consistent fleet metadata. The China case uses Chinese/CNY 2025; the US case uses English/USD 2024. Both cover 15 years and 10 vehicles. Lifetime savings are 3,900 kg and 8,090.4576 kg CO2e per vehicle respectively, or 39 t and 80.904576 t for each fleet. Costs are whole-fleet lifetime amounts.

所有制造、电池、运输、维护、回收及能源排放因子均为明确标注的合成假设，可替换为真实清单；美国 EPA 车型标称能耗仅作为独立来源事实保留。这不是官方车型全生命周期评价或 GREET 实际运行结果。

All lifecycle quantities, energy emission factors, retrofit effects and costs are explicitly synthetic and replaceable. EPA nominal fuel economy remains a separate source fact. These examples are not official vehicle LCAs or GREET results. See [methodology](../../docs/lifecycle-methodology.en.md).
