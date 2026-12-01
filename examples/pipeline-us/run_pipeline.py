"""Verify all three installed English CLIs using a US-market scenario offline."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run(module, *arguments):
    result = subprocess.run([sys.executable, '-I', '-m', module, *map(str, arguments)],
                            capture_output=True, text=True, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'{module} failed: {result.stderr}')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def near(actual, expected, label):
    check(math.isclose(float(actual), expected, rel_tol=1e-11, abs_tol=5e-9),
          f'{label}: {actual!r} differs from {expected!r}')


def pipeline(destination):
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    scenario_file = destination / 'benchmark-crossover.json'
    measure_file = destination / 'fleet-measure.csv'
    run('china_vehicle_benchmark', 'crossover', '--lang', 'en', '--market', 'US',
        '--scenario', 'epa-47343-operation', '--reduction', '1', '--vehicle-count', '10',
        '--evaluation-years', '5', '--manufacturing-baseline', '6000',
        '--manufacturing-delta', '600', '--out', scenario_file)
    scenario = read(scenario_file)
    near(sum(s['distance_km'] for s in scenario['stages']), 96560.64, '60,000 miles in km')
    check(scenario['currency'] == 'USD' and scenario['currency_year'] == 2024, 'US currency basis lost')
    check(scenario['provenance']['source_scenario_id'] == 'epa-47343-operation', 'EPA scenario link lost')
    check(scenario['provenance']['sources'], 'Full source records missing')
    run('vehicle_carbon_crossover', scenario_file, '--lang', 'en', '--units', 'us',
        '--out', destination / 'crossover', '--fleet-csv', measure_file,
        '--upfront-cost', '7000', '--net-cost', '2800', '--measure-id', 'benchmark-lightweight',
        '--group', 'US passenger fleet retrofit')
    result = read(destination / 'crossover' / 'summary.json')
    near(result['baseline_total_kg'], 25467.832032, 'baseline kg per vehicle')
    near(result['improved_total_kg'], 23171.012832, 'counterfactual kg per vehicle')
    near(result['net_abatement_kg'], 2296.8192, 'net kg per vehicle')
    near(result['sustained_breakeven_km'], 20000, 'canonical crossover km')
    check(result['input']['provenance'] == scenario['provenance'], 'Source provenance changed')
    with measure_file.open(encoding='utf-8-sig', newline='') as stream:
        measure = next(csv.DictReader(stream))
    near(measure['abatement_t'], 22.968192, 'fleet metric tonnes')
    check(measure['currency'] == 'USD' and measure['currency_year'] == '2024', 'Fleet currency basis lost')
    near(measure['vehicle_count'], 10, 'vehicle count')
    near(measure['evaluation_years'], 5, 'evaluation years')
    for mode in ('budget', 'target'):
        arguments = ['--lang', 'en', mode, measure_file, HERE / 'additional-measures.csv',
                     '--budget', '12000', '--output-dir', destination / mode]
        if mode == 'target':
            arguments.extend(['--target', '14'])
        run('abatement_budget', *arguments)
    budget, target = [read(destination / mode / 'summary.json') for mode in ('budget', 'target')]
    check(budget['best']['selected_ids'] == ['benchmark-lightweight', 'delivery-route'], 'Budget selection differs')
    near(budget['best']['abatement_t'], 32.968192, 'budget fleet tonnes')
    near(budget['best']['net_cost'], 1600, 'budget whole-life USD cost')
    check(target['best']['selected_ids'] == ['delivery-route', 'official-tuning'], 'Target selection differs')
    near(target['best']['abatement_t'], 14, 'target fleet tonnes')
    near(target['best']['net_cost'], -2100, 'target whole-life USD cost')
    imported = next(m for m in budget['best']['selected_measures'] if m['id'] == 'benchmark-lightweight')
    for key in ('scenario_id', 'currency', 'currency_year', 'vehicle_count', 'evaluation_years'):
        check(imported[key] == measure[key], f'Optimizer dropped {key}')
    near(imported['abatement_t'], 22.968192, 'vehicle count must not be multiplied twice')
    check(budget['units']['abatement'] == 't CO2e', 'Metric-tonne abatement unit lost')
    verification = {'status': 'passed', 'market': 'US', 'language': 'en',
                    'horizon_miles': 60000, 'horizon_km': 96560.64,
                    'net_abatement_kg_per_vehicle': 2296.8192, 'vehicle_count': 10,
                    'fleet_metric_tonnes_CO2e': 22.968192, 'currency': 'USD', 'currency_year': 2024,
                    'budget_abatement_t': 32.968192, 'budget_net_cost': 1600,
                    'target_abatement_t': 14, 'target_net_cost': -2100,
                    'data_note': 'EPA nominal fuel economy; all retrofit, emissions-factor, operating and investment assumptions are illustrative.',
                    'execution': 'Three installed CLIs executed in isolated Python subprocesses, entirely offline.'}
    (destination / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n', encoding='utf-8')
    return verification


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('results/pipeline-us'))
    args = parser.parse_args()
    try:
        print(json.dumps(pipeline(args.out), indent=2))
        return 0
    except (OSError, ValueError, KeyError, AssertionError, RuntimeError, StopIteration) as error:
        print(f'US pipeline failed: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
