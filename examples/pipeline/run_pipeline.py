"""Run and verify the three installed project CLIs without network access.

Use `python examples/pipeline/run_pipeline.py --out results/pipeline` after
installing all three projects into the same Python environment. Child Python
processes use isolated mode so local source directories cannot mask a broken
installation. The only inputs are bundled synthetic fixtures.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys


HERE = Path(__file__).resolve().parent


def run(module: str, *arguments: str) -> None:
    result = subprocess.run([sys.executable, "-I", "-m", module, *map(str, arguments)],
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{module} exited {result.returncode}: {result.stderr}")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def equal_number(actual, expected, label):
    check(math.isclose(float(actual), float(expected), rel_tol=1e-12, abs_tol=1e-9),
          f"{label}: {actual!r} != {expected!r}")


def pipeline(destination: Path) -> dict:
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    scenario_path = destination / "benchmark-crossover.json"
    measure_path = destination / "fleet-measure.csv"

    # 1. Export actual benchmark CLI output, not a manually duplicated JSON.
    run("china_vehicle_benchmark", "crossover", "--scenario", "sedan-home",
        "--vehicle-count", "10", "--evaluation-years", "5", "--reduction", "1",
        "--manufacturing-delta", "600", "--out", scenario_path)
    scenario = read_json(scenario_path)
    check(scenario["scenario_id"] == "sedan-home-lightweight", "scene ID lost")
    equal_number(sum(s["distance_km"] for s in scenario["stages"]), 60000, "horizon")
    check(scenario["provenance"]["source_scenario_id"] == "sedan-home", "original scene lost")
    check(scenario["provenance"]["sources"], "original sources missing")

    # 2. Analyze that file and export whole-fleet tonnes with whole-fleet costs.
    run("vehicle_carbon_crossover", scenario_path, "--out", destination / "crossover",
        "--fleet-csv", measure_path, "--upfront-cost", "7000", "--net-cost", "2800",
        "--measure-id", "benchmark-lightweight", "--group", "乘用车队改造")
    crossover = read_json(destination / "crossover" / "summary.json")
    equal_number(crossover["baseline_total_kg"], 15750, "baseline total kg/vehicle")
    equal_number(crossover["improved_total_kg"], 14850, "improved total kg/vehicle")
    equal_number(crossover["net_abatement_kg"], 900, "net kg/vehicle")
    equal_number(crossover["sustained_breakeven_km"], 24000, "persistent crossover km")
    check(crossover["units"]["net_abatement"] == "kg CO2e/vehicle", "per-vehicle unit lost")
    check(crossover["input"]["provenance"] == scenario["provenance"], "source provenance changed")
    with measure_path.open(encoding="utf-8-sig", newline="") as handle:
        measure = next(csv.DictReader(handle))
    equal_number(measure["abatement_t"], 900 / 1000 * 10, "fleet tonnes")
    for key, expected in [("scenario_id", scenario["scenario_id"]), ("currency", "CNY"),
                          ("currency_year", "2025")]:
        check(measure[key] == expected, f"fleet {key} lost")
    equal_number(measure["vehicle_count"], 10, "fleet vehicle count")
    equal_number(measure["evaluation_years"], 5, "fleet evaluation years")

    # 3. Import the actual CSV into both optimizer objectives, with independent
    # synthetic measures belonging to separate fleets (no overlapping effects).
    other_measures = HERE / "additional-measures.csv"
    run("abatement_budget", "budget", measure_path, other_measures,
        "--budget", "12000", "--output-dir", destination / "budget")
    run("abatement_budget", "target", measure_path, other_measures,
        "--budget", "12000", "--target", "14", "--output-dir", destination / "target")
    budget = read_json(destination / "budget" / "summary.json")
    target = read_json(destination / "target" / "summary.json")
    check(budget["best"]["selected_ids"] == ["benchmark-lightweight", "delivery-route"], "budget selection changed")
    equal_number(budget["best"]["abatement_t"], 19, "budget abatement t")
    equal_number(budget["best"]["net_cost"], 1600, "budget whole-fleet net cost")
    check(target["best"]["selected_ids"] == ["delivery-route", "official-tuning"], "target selection changed")
    equal_number(target["best"]["abatement_t"], 14, "target abatement t")
    equal_number(target["best"]["net_cost"], -2100, "target whole-fleet net cost")
    imported = next(row for row in budget["best"]["selected_measures"] if row["id"] == "benchmark-lightweight")
    for key in ("scenario_id", "vehicle_count", "evaluation_years", "currency", "currency_year"):
        check(imported[key] == measure[key], f"optimizer dropped {key}")
    equal_number(imported["abatement_t"], 9, "optimizer must not multiply vehicle count again")
    check(budget["units"]["abatement"] == "t CO2e", "optimizer tonnes unit lost")

    verification = {"schema_version": 1, "status": "passed",
                    "data_status": "合成示例", "scenario_id": scenario["scenario_id"],
                    "source_scenario_id": scenario["provenance"]["source_scenario_id"],
                    "horizon_km": 60000, "persistent_crossover_km": 24000,
                    "net_abatement_kg_per_vehicle": 900, "vehicle_count": 10,
                    "fleet_abatement_t": 9, "evaluation_years": 5,
                    "currency": "CNY", "currency_year": 2025,
                    "budget_best_abatement_t": 19, "budget_best_net_cost": 1600,
                    "target_best_abatement_t": 14, "target_best_net_cost": -2100,
                    "provenance_check": "Full source objects preserved in crossover/summary.json input.provenance; CSV/optimizer preserve scenario ID linkage.",
                    "execution": "All three installed CLIs executed with python -I -m; no network calls."}
    (destination / "verification.json").write_text(json.dumps(verification, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return verification


def main():
    parser = argparse.ArgumentParser(description="离线复现并验收三个项目的数据交换流程")
    parser.add_argument("--out", type=Path, default=Path("results/pipeline"))
    args = parser.parse_args()
    try:
        result = pipeline(args.out)
    except (OSError, ValueError, KeyError, StopIteration, AssertionError, RuntimeError) as exc:
        print(f"Pipeline verification failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
