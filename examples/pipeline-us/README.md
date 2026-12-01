# English / US cross-project example

Install all three sibling repositories into the same Python 3.11+ environment:

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux: source .venv/bin/activate
python -m pip install ./china-vehicle-benchmark ./vehicle-carbon-crossover ./abatement-budget
python china-vehicle-benchmark/examples/pipeline-us/run_pipeline.py --out results/pipeline-us
```

After installation, this runner uses all three **installed English CLIs** in isolated subprocesses and needs no network. It exports a US operating scenario, calculates a synthetic retrofit, converts per-vehicle kilograms into whole-fleet metric tonnes, then solves both investment objectives in 2024 USD. It preserves the original EPA source link, currency year, evaluation period and fleet size.

The nominal starting vehicle is the 2024 Toyota Corolla, FuelEconomy.gov record **47343**, rated **35 US mpg**. All operating and retrofit parameters are illustrative: 12,000 miles per year over five years, 10 vehicles, a reduction of 1 L/100 km, manufacturing emissions of 6,000 versus 6,600 kg CO2e per vehicle, and an assumed gasoline factor of 3 kg CO2e/L. The factor is a synthetic common-boundary assumption, not an EPA tailpipe factor.

| Check | Expected result |
|---|---:|
| Horizon | 60,000 miles = 96,560.64 km |
| Sustained crossover | 20,000 km = about 12,427.42 miles |
| Net saving per vehicle | 2,296.8192 kg CO2e |
| Ten-vehicle fleet saving | 22.968192 **metric tonnes** CO2e |
| USD 12,000 budget | Retrofit + independent route optimization: 32.968192 t, USD 1,600 net cost |
| Target of 14 t, same budget | Route optimization + independent maintenance: 14 t, USD 2,100 net savings |

The two additional measures concern separate fleets and are explicitly synthetic, so their effects can be added without overlap. Both objectives receive complete whole-fleet costs and abatement; the optimizer does not multiply vehicle count again. Future savings never reduce upfront budget requirements. Currency conversion and tax-credit assumptions are not applied.

See [expected](expected) for reproducible CSV, JSON and SVG outputs. Any numeric or provenance mismatch makes the runner exit with a nonzero status. Full-precision calculation results stay in JSON; fleet CSV quantities follow the downstream optimizer's documented decimal precision.
