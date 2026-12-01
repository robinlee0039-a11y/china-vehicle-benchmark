import copy
import csv
import io
import json
import math
import unittest

from china_vehicle_benchmark.model import compare, export_csv, export_crossover, load_dataset, result_svg
from china_vehicle_benchmark.units import KM_PER_MILE, L_PER_US_GALLON, TONNES_PER_SHORT_TON, energy_from_us, energy_to_us, localize_error, overrides_from_display


class USLocalizationTests(unittest.TestCase):
    def setUp(self):
        self.us = load_dataset(market="US")

    def test_unchanged_china_coverage(self):
        cn = load_dataset()
        self.assertEqual((len(cn["vehicles"]), len(cn["scenarios"])), (34, 35))

    def test_us_coverage_and_source_native_facts(self):
        self.assertEqual((len(self.us["vehicles"]), len(self.us["scenarios"])), (36, 36))
        rows = {v["id"]: v for v in self.us["vehicles"]}
        self.assertEqual(rows["epa-47343"]["source_native"]["comb08"], 35)
        self.assertEqual(rows["epa-47243"]["source_native"]["comb08"], 57)
        self.assertEqual(rows["epa-47909"]["source_native"]["combE"], 25.4472)
        self.assertEqual(rows["epa-47500"]["source_native"]["combinedUF"], .677)
        self.assertEqual(rows["epa-47500"]["energy_kind"], "user")

    def test_exact_physical_conversions(self):
        l100 = 100 * L_PER_US_GALLON / (35 * KM_PER_MILE)
        self.assertAlmostEqual(100 / energy_to_us(l100, "gasoline"), 35)
        self.assertAlmostEqual(energy_to_us(14, "electricity"), 22.530816)
        for energy in ("gasoline", "diesel", "electricity", "hydrogen"):
            self.assertAlmostEqual(energy_from_us(energy_to_us(10, energy), energy), 10)

    def test_native_inputs_convert_before_calculation(self):
        overrides = overrides_from_display({"epa-47343-operation": {"annual_distance": 12000, "payload": 10, "prices": {"gasoline": 3.5}}}, "us")
        row = overrides["epa-47343-operation"]
        self.assertAlmostEqual(row["annual_km"], 19312.128)
        self.assertAlmostEqual(row["payload_t"], 9.0718474)
        self.assertAlmostEqual(row["prices"]["gasoline"], 3.5 / L_PER_US_GALLON)
        for invalid in (True, "12000", math.inf, -1):
            with self.assertRaises(ValueError):
                overrides_from_display({"s": {"annual_distance": invalid}}, "us")

    def test_us_costs_never_use_cny_keys(self):
        result = compare(self.us, ["epa-47343-operation"], lang="en", units="us")
        row = result["rows"][0]
        self.assertEqual(row["currency"], "USD")
        self.assertFalse(any("cny" in key for key in row))
        self.assertAlmostEqual(row["annual_energy_cost"], 12000 / 35 * 3.5)
        self.assertAlmostEqual(row["display"]["gasoline_mpg"], 35)
        self.assertAlmostEqual(row["display"]["g_per_vehicle_distance"], row["g_per_vehicle_km"] * KM_PER_MILE)
        self.assertNotIn("cny", export_csv(result).splitlines()[0])
        self.assertNotRegex(result_svg(result), r"[\u4e00-\u9fff]")

    def test_us_freight_short_ton_miles(self):
        result = compare(self.us, ["us-heavy-truck-operation"], units="us")
        row = result["rows"][0]
        self.assertEqual(row["display"]["transport_unit"], "short-ton-mile")
        self.assertAlmostEqual(row["display"]["g_per_transport_unit"], row["g_per_transport_unit"] * TONNES_PER_SHORT_TON * KM_PER_MILE)

    def test_phev_modes_not_double_counted(self):
        result = compare(self.us, ["epa-47500-operation"], units="us")
        row = result["rows"][0]
        self.assertAlmostEqual(row["display"]["energy_per_100_distance"]["gasoline"], .5 * 100 / 48)
        self.assertAlmostEqual(row["display"]["energy_per_100_distance"]["electricity"], .5 * 29)
        self.assertEqual(len(row["stages"]), 2)
        exported = export_crossover(self.us, "epa-47500-operation", energy="electricity", reduction=1, lang="en")
        self.assertIn("baseline_energy_per_100km", exported["stages"][0])
        self.assertEqual(exported["stages"][1]["improved_energy_per_100km"]["electricity"], 0)
        self.assertEqual(exported["currency"], "USD")
        self.assertNotRegex(exported["provenance"]["note"], r"[\u4e00-\u9fff]")

    def test_market_currency_year_and_boundary_separate_baselines(self):
        data = copy.deepcopy(self.us)
        ids = ["epa-47343-operation", "epa-47243-operation"]
        next(s for s in data["scenarios"] if s["id"] == ids[1])["currency_year"] = 2023
        result = compare(data, ids)
        self.assertEqual(result["rows"][1]["equal_service_baseline_id"], ids[1])
        cn = load_dataset()
        mixed = {"schema_version": 1, "sources": cn["sources"] + data["sources"], "vehicles": cn["vehicles"] + data["vehicles"], "scenarios": cn["scenarios"] + data["scenarios"]}
        result = compare(mixed, ["sedan-home", ids[0]])
        self.assertIsNone(result["currency"])
        self.assertEqual(result["rows"][1]["equal_service_baseline_id"], ids[0])

    def test_english_error_translation(self):
        self.assertEqual(localize_error("annual_km: 应为有限数字", "en"), "annual_km: must be a finite number")

    def test_chinese_language_us_svg_has_mile_units(self):
        svg = result_svg(compare(self.us, ["epa-47343-operation"], lang="zh", units="us"))
        self.assertIn("g CO₂e/车英里", svg)
        self.assertNotIn("g CO₂e/车公里", svg)

    def test_english_missing_labels_include_price_and_payload(self):
        data = copy.deepcopy(self.us)
        scenario = next(s for s in data["scenarios"] if s["id"] == "us-heavy-truck-operation")
        scenario["payload_t"] = None
        scenario["stages"][0]["prices"] = {}
        labels = compare(data, [scenario["id"]], lang="en")["rows"][0]["missing"]
        self.assertEqual(labels, ["Energy price", "Actual payload or occupancy", "TCO cost inputs"])


if __name__ == "__main__":
    unittest.main()
