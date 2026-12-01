import copy
import csv
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

from china_vehicle_benchmark.model import calculate, compare, export_crossover, export_csv, load_dataset, result_svg, validate_dataset


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.data = load_dataset()

    def parts(self, sid):
        s = next(s for s in self.data["scenarios"] if s["id"] == sid)
        return next(v for v in self.data["vehicles"] if v["id"] == s["vehicle_id"]), s

    def test_all_eight_classes_cover_all_four_powertrains(self):
        keys = ["轿车", "SUV", "MPV", "轻卡", "中卡", "重型载货", "牵引车", "客车"]
        for key in keys:
            vs = [v for v in self.data["vehicles"] if v["energy_kind"] == "合成示例" and (v["body"] == key or v.get("mass_class") == key or (key == "重型载货" and v["body"] == "载货车" and v["mass_class"] == "重卡"))]
            powers = {v["powertrain"] for v in vs}
            self.assertTrue({"纯电", "油电混动 HEV", "插电混动 PHEV"} <= powers, (key, powers))
            self.assertTrue(bool(powers & {"汽油", "柴油"}))
        self.assertEqual(len(self.data["vehicles"]), 34)
        self.assertEqual(len(self.data["scenarios"]), 35)

    def test_heavy_freight_acceptance(self):
        v, s = self.parts("heavy-truck-work")
        r = calculate(v, s)
        self.assertEqual(r["annual_emissions_kg"], 90000)
        self.assertEqual(r["transport_work"], 750000)
        self.assertEqual(r["g_per_transport_unit"], 120)

    def test_passenger_and_tco_acceptance(self):
        v, s = self.parts("sedan-home")
        v["energy_per_100km"]["gasoline"] = 7.2
        s["annual_km"] = s["stages"][0]["km"] = 10000
        s["stages"][0]["prices"]["gasoline"] = 5
        s["cost"] = {"purchase": 100000, "maintenance_per_year": 2400, "residual": 25000}
        r = calculate(v, s)
        self.assertEqual(r["g_per_vehicle_km"], 180)
        self.assertEqual(r["g_per_transport_unit"], 120)
        self.assertEqual(r["tco_cny"], 105000)

    def test_one_configuration_two_scenarios(self):
        r = compare(self.data, ["sedan-home", "sedan-ridehail"])
        self.assertEqual((r["configuration_count"], r["scenario_count"]), (1, 2))

    def test_mixed_energy_adds_emissions_and_fees(self):
        v, s = self.parts("phev-sedan-home")
        r = calculate(v, s)
        self.assertAlmostEqual(r["g_per_vehicle_km"], (2.6 * 2.5 + 7.7 * .55) * 10)
        self.assertAlmostEqual(r["cny_per_vehicle_km"], (2.6 * 8 + 7.7 * .8) / 100)
        self.assertEqual(r["energy_units"], {"gasoline": "L", "electricity": "kWh"})

    def test_missing_price_only_suppresses_cost(self):
        v, s = self.parts("sedan-home")
        s["stages"][0]["prices"] = {}
        r = calculate(v, s)
        self.assertIsNone(r["annual_energy_cost_cny"])
        self.assertIsNone(r["tco_cny"])
        self.assertGreater(r["annual_emissions_kg"], 0)

    def test_missing_payload_only_suppresses_transport(self):
        v, s = self.parts("heavy-truck-work")
        s["payload_t"] = None
        r = calculate(v, s)
        self.assertIsNone(r["g_per_transport_unit"])
        self.assertEqual(r["annual_emissions_kg"], 90000)

    def test_full_empty_running_has_emissions_no_transport(self):
        v, s = self.parts("heavy-truck-work")
        r = calculate(v, s, {"empty_ratio": 1})
        self.assertIsNone(r["g_per_transport_unit"])
        self.assertEqual(r["annual_emissions_kg"], 90000)

    def test_stage_weighting_and_mileage_override(self):
        v, s = self.parts("sedan-home")
        s["stages"] = [{"km": 3000, "energy_per_100km": {"gasoline": 4}, "factors": {"gasoline": {"value": 2.5, "unit": "kg CO2e/L", "source_id": "synthetic-method"}}, "prices": {"gasoline": 8}}, {"km": 9000, "energy_per_100km": {"gasoline": 8}, "factors": {"gasoline": {"value": 2.5, "unit": "kg CO2e/L", "source_id": "synthetic-method"}}, "prices": {"gasoline": 8}}]
        validate_dataset(self.data)
        r = calculate(v, s, {"annual_km": 24000})
        self.assertAlmostEqual(r["energy_per_100km"]["gasoline"], 7)
        self.assertEqual(r["annual_emissions_kg"], 4200)

    def test_validation_missing_factor_locates_stage(self):
        self.data["scenarios"][0]["stages"][0]["factors"] = {}
        with self.assertRaisesRegex(ValueError, r"scenarios\[0\].stages\[0\].factors.gasoline"):
            validate_dataset(self.data)

    def test_validation_unit_mismatch(self):
        self.data["scenarios"][0]["stages"][0]["factors"]["gasoline"]["unit"] = "kg CO2e/kWh"
        with self.assertRaisesRegex(ValueError, "分母不匹配"):
            validate_dataset(self.data)

    def test_bad_shapes_and_nonfinite_rejected(self):
        for table in ("vehicles", "scenarios", "sources"):
            data = copy.deepcopy(self.data)
            data[table][0] = None
            with self.assertRaises(ValueError):
                validate_dataset(data)
        for val in (math.inf, math.nan, -1, True):
            data = copy.deepcopy(self.data)
            data["scenarios"][0]["annual_km"] = val
            with self.assertRaises(ValueError):
                validate_dataset(data)
        self.data["schema_version"] = True
        with self.assertRaises(ValueError):
            validate_dataset(self.data)

    def test_unknown_model_year_allowed(self):
        self.assertIsNone(next(v for v in self.data["vehicles"] if v["id"] == "audi-a3-enjoy")["model_year"])

    def test_public_nominal_values_and_missing_real_costs(self):
        r = compare(self.data, ["audi-a3-enjoy-home", "audi-a3-premium-home"])
        for actual, expected in zip([x["energy_per_100km"]["gasoline"] for x in r["rows"]], [5.87, 6.04]):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(r["rows"][0]["consumption_basis"], "标称")
        self.assertIsNone(r["rows"][0]["tco_cny"])
        self.assertEqual(r["rows"][0]["factor_kind"], "合成示例")

    def test_different_contexts_have_own_service_baseline(self):
        self.data["scenarios"][1]["region"] = "不同地区"
        r = compare(self.data, ["sedan-home", "electric-sedan-home"])
        self.assertEqual(r["rows"][1]["equal_service_baseline_id"], "electric-sedan-home")

    def test_equal_transport_savings(self):
        r = compare(self.data, ["sedan-home", "electric-sedan-home"])
        self.assertAlmostEqual(r["rows"][1]["equal_service_annual_saving_kg"], 1026)

    def test_export_provenance_and_effective_prices(self):
        r = compare(self.data, ["sedan-home"], {"sedan-home": {"prices": {"gasoline": 9}}})
        text = export_csv(r)
        row = next(csv.DictReader(io.StringIO(text)))
        self.assertEqual(json.loads(row["stages_json"])[0]["prices"]["gasoline"], 9)
        self.assertEqual(row["price_kind"], "用户输入")
        self.assertTrue(json.loads(row["sources_json"])[0]["locator"])

    def test_crossover_contract(self):
        r = export_crossover(self.data, "sedan-home")
        self.assertEqual(r["baseline"]["energy_per_100km"]["gasoline"], 6.5)
        self.assertEqual(r["improved"]["energy_per_100km"]["gasoline"], 5.5)
        self.assertEqual(sum(s["distance_km"] for s in r["stages"]), 60000)
        self.assertEqual(r["vehicle_count"], 10)
        self.assertEqual(r["improved"]["manufacturing_kg"], 6600)
        self.assertTrue(r["provenance"]["sources"])

    def test_crossover_bev_and_diesel_supported(self):
        bev = export_crossover(self.data, "electric-sedan-home", reduction=2)
        self.assertEqual(bev["improved"]["energy_per_100km"], {"electricity": 12})
        self.assertEqual(bev["improved"]["energy_units"], {"electricity": "kWh"})
        diesel = export_crossover(self.data, "heavy-truck-work", reduction=3)
        self.assertEqual(diesel["improved"]["energy_per_100km"], {"diesel": 27})

    def test_crossover_phev_selected_energy_retains_other_energy(self):
        result = export_crossover(self.data, "phev-sedan-home", energy="electricity", reduction=1.2)
        self.assertEqual(result["improved"]["energy_per_100km"]["gasoline"], 2.6)
        self.assertAlmostEqual(result["improved"]["energy_per_100km"]["electricity"], 6.5)
        with self.assertRaises(ValueError):
            export_crossover(self.data, "phev-sedan-home", energy="electricity", reduction=8)
        with self.assertRaises(ValueError):
            export_crossover(self.data, "electric-sedan-home", energy="gasoline")

    def test_cli_utf8_even_when_console_defaults_cp1252(self):
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        with tempfile.TemporaryDirectory() as directory:
            proc = subprocess.run([sys.executable, "-m", "china_vehicle_benchmark", "compare", "--scenario", "sedan-home", "--out", directory], env=env, capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", errors="replace"))
            self.assertIn("已导出", proc.stdout.decode("utf-8"))

    def test_svg_escapes_user_text(self):
        r = compare(self.data, ["sedan-home"])
        r["rows"][0]["name"] = '<script>alert(1)</script>'
        svg = result_svg(r)
        self.assertNotIn('<script>', svg)
        self.assertIn('&lt;script&gt;', svg)


if __name__ == "__main__":
    unittest.main()
