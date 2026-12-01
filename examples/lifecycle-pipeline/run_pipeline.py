"""Exercise all three installed CLIs with complete China and US lifetime inventories."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys


def run(module, *arguments):
    result = subprocess.run([sys.executable, "-I", "-m", module, *map(str, arguments)],
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{module}: {result.stderr}")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def near(actual, expected, label):
    check(math.isclose(float(actual), expected, rel_tol=1e-11, abs_tol=5e-8),
          f"{label}: {actual!r} differs from {expected!r}")


def pipeline(destination):
    destination = destination.resolve()
    verification = []
    cases = [("CN", "zh", "sedan-home", 180000, 2.5, "CNY", 2025),
             ("US", "en", "epa-47343-operation", 289681.92, 3.0, "USD", 2024)]
    for market, language, scenario_id, km, factor, currency, currency_year in cases:
        folder = destination / market.lower()
        folder.mkdir(parents=True, exist_ok=True)
        scenario_file = folder / "benchmark-crossover.json"
        measure_file = folder / "fleet-measure.csv"
        run("china_vehicle_benchmark", "crossover", "--market", market, "--lang", language,
            "--analysis-basis", "lifecycle", "--scenario", scenario_id, "--energy", "gasoline",
            "--reduction", "1", "--manufacturing-delta", "600", "--vehicle-count", "10",
            "--out", scenario_file)
        scenario = read(scenario_file)
        near(sum(stage["distance_km"] for stage in scenario["stages"]), km, "full lifetime distance")
        near(scenario["evaluation_years"], 15, "lifetime years")
        check(scenario["currency"] == currency and scenario["currency_year"] == currency_year,
              "currency basis changed")
        check(scenario["provenance"]["source_scenario_id"] == scenario_id, "original scenario lost")
        check(scenario["provenance"]["sources"], "source records lost")
        for vehicle in ("baseline", "improved"):
            inventory = scenario[vehicle]["lifecycle"]
            near(inventory["lifetime_km"], km, "inventory lifetime")
            near(sum(entry["value"] for entry in inventory["production"].values()),
                 scenario[vehicle]["manufacturing_kg"], "production counted once")
        run("vehicle_carbon_crossover", scenario_file, "--lang", language,
            "--units", "us" if market == "US" else "metric", "--out", folder / "crossover",
            "--fleet-csv", measure_file, "--upfront-cost", "7000", "--net-cost", "2800",
            "--measure-id", "lifetime-retrofit", "--group", f"{market} passenger fleet")
        result = read(folder / "crossover" / "summary.json")
        expected_kg = km * factor / 100 - 600
        near(result["net_abatement_kg"], expected_kg, "per-vehicle lifetime abatement")
        check(result["lifecycle_metadata"]["coverage"] == "complete", "not a complete lifetime")
        check(result["lifecycle_metadata"]["end_of_life_applied"], "end of life omitted")
        check(result["input"]["provenance"] == scenario["provenance"], "source provenance changed")
        phase_keys = ("materials", "assembly", "initial_battery", "distribution", "energy_total",
                      "maintenance", "replacements", "end_of_life_processing", "recycling_credit")
        for vehicle in ("baseline", "improved"):
            phases = result["lifecycle_breakdown_kg"][vehicle]
            near(sum(phases[key] for key in phase_keys), phases["total"], "phase total")
            near(phases["total"], result[f"{vehicle}_total_kg"], "summary total")
        with measure_file.open(encoding="utf-8-sig", newline="") as stream:
            measure = next(csv.DictReader(stream))
        near(measure["abatement_t"], expected_kg * 10 / 1000, "whole-fleet metric tonnes")
        near(measure["evaluation_years"], 15, "fleet evaluation years")
        check(measure["emissions_basis"] == "cradle_to_grave" and measure["lifecycle_coverage"] == "complete",
              "lifecycle scope lost in CSV")
        for mode in ("budget", "target"):
            args = ["--lang", language, mode, measure_file, "--budget", "7000",
                    "--output-dir", folder / mode]
            if mode == "target":
                args.extend(["--target", "20"])
            run("abatement_budget", *args)
            optimized = read(folder / mode / "summary.json")
            check(optimized["best"]["selected_ids"] == ["lifetime-retrofit"], "measure not selected")
            near(optimized["best"]["abatement_t"], expected_kg * 10 / 1000, "no second fleet multiplication")
            near(optimized["best"]["net_cost"], 2800, "whole-fleet lifetime cost")
            imported = optimized["best"]["selected_measures"][0]
            for key in ("scenario_id", "currency", "currency_year", "vehicle_count", "evaluation_years",
                        "emissions_basis", "lifecycle_boundary_id", "lifecycle_allocation_method",
                        "lifecycle_energy_factor_scope", "lifecycle_coverage", "lifetime_km"):
                check(imported[key] == measure[key], f"optimizer dropped {key}")
        verification.append({"market": market, "language": language, "status": "passed",
                             "lifetime_km": km, "lifetime_years": 15, "vehicle_count": 10,
                             "net_abatement_kg_per_vehicle": expected_kg,
                             "fleet_metric_tonnes_CO2e": expected_kg / 100,
                             "currency": currency, "currency_year": currency_year,
                             "whole_fleet_upfront_cost": 7000, "whole_fleet_lifetime_net_cost": 2800})
    report = {"status": "passed", "cases": verification,
              "execution": "Three installed CLIs executed in isolated Python subprocesses, entirely offline.",
              "data_note": "All lifecycle inventories, factors, retrofit effects and costs are synthetic scenario assumptions. EPA nominal fuel economy is retained as a separate source fact."}
    (destination / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/lifecycle-pipeline"))
    args = parser.parse_args()
    try:
        print(json.dumps(pipeline(args.out), ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, AssertionError, RuntimeError, StopIteration) as error:
        print(f"Lifecycle pipeline failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
