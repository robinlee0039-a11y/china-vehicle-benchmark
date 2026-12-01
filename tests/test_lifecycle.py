import copy
import json
import math
import unittest

from china_vehicle_benchmark.lifecycle import calculate_lifecycle, compare_lifecycle, export_lifecycle_crossover, repeated_stage_profile
from china_vehicle_benchmark.model import load_dataset


def fixture():
    def e(value):
        return {"value": value, "source": "Hand-calculable synthetic fixture", "kind": "synthetic", "year": 2024, "region": "US"}
    data = load_dataset(market="US")
    s = next(s for s in data["scenarios"] if s["id"] == "epa-47343-operation")
    v = next(v for v in data["vehicles"] if v["id"] == s["vehicle_id"])
    v["energy_per_100km"] = {"gasoline": 2}
    s.update(annual_km=1000, occupancy=2, evaluation_years=2, cost={"purchase": 1000, "maintenance_per_year": 10, "residual": 100})
    s["stages"] = [{"km": 1000, "factors": {"gasoline": {"value": 3, "unit": "kg CO2e/L", "source_id": "us-assumptions"}}, "prices": {"gasoline": 4}}]
    s["lifecycle"] = {"schema_version": 1, "boundary_id": "hand-fixture", "lifetime_km": 2000, "lifetime_years": 2, "energy_factor_scope": "well_to_wheel", "production": {"materials_kg": e(100), "assembly_kg": e(20), "battery_kg": e(10)}, "distribution_kg": e(5), "maintenance_kg_per_km": e(.01), "replacement_events": [{"id": "b1", "distance_km": 1000, "category": "battery_replacement", "emissions_kg": e(30), "cost": 40}], "end_of_life": {"processing_kg": e(10), "recycling_credit_kg": e(5), "allocation_method": "avoided_burden"}, "excluded_processes": ["roads"], "maintenance_cost_includes_replacements": False}
    return data, v, s


class LifecycleTests(unittest.TestCase):
    def test_hand_calculation_and_no_production_double_count(self):
        _, v, s = fixture()
        r = calculate_lifecycle(v, s)
        self.assertEqual(r["total_kg"], 310)
        self.assertEqual(r["lifecycle_breakdown_kg"]["energy_total"], 120)
        self.assertIsNone(r["lifecycle_breakdown_kg"]["energy_operation"])
        self.assertEqual(r["tco"], 1120)
        self.assertEqual(r["coverage"], "complete")
        self.assertEqual(r["g_per_vehicle_km"], 155)
        self.assertEqual(r["g_per_transport_unit"], 77.5)

    def test_split_equivalent_and_overlap_rejected(self):
        _, v, s = fixture()
        s["lifecycle"]["energy_factor_scope"] = "split"
        s["stages"][0]["factors"]["gasoline"].update(value=2, upstream_value=1, upstream_source="Synthetic fuel production")
        r = calculate_lifecycle(v, s)
        self.assertEqual(r["total_kg"], 310)
        self.assertEqual(r["lifecycle_breakdown_kg"]["energy_operation"], 80)
        self.assertEqual(r["lifecycle_breakdown_kg"]["energy_upstream"], 40)
        s["lifecycle"]["energy_factor_scope"] = "well_to_wheel"
        with self.assertRaisesRegex(ValueError, "double counting"):
            calculate_lifecycle(v, s)

    def test_missing_is_null_known_subtotal_is_labeled(self):
        _, v, s = fixture()
        s["lifecycle"]["production"]["materials_kg"] = None
        r = calculate_lifecycle(v, s)
        self.assertIsNone(r["total_kg"])
        self.assertEqual(r["known_subtotal_kg"], 210)
        self.assertIn("lifecycle.production.materials_kg", r["missing"])
        del s["lifecycle"]
        self.assertIsNone(calculate_lifecycle(v, s)["total_kg"])

    def test_events_at_right_time_and_end_of_life_only_at_lifetime(self):
        _, v, s = fixture()
        before = calculate_lifecycle(v, s, horizon_km=999)
        at = calculate_lifecycle(v, s, horizon_km=1000)
        self.assertEqual(before["lifecycle_breakdown_kg"]["replacements"], 0)
        self.assertEqual(at["lifecycle_breakdown_kg"]["replacements"], 30)
        self.assertEqual(at["lifecycle_breakdown_kg"]["end_of_life_processing"], 0)
        self.assertEqual(at["lifecycle_breakdown_kg"]["recycling_credit"], 0)
        self.assertEqual(at["coverage"], "observation_period")
        self.assertEqual(calculate_lifecycle(v, s)["lifecycle_breakdown_kg"]["recycling_credit"], -5)

    def test_event_cost_once_or_unknown_and_inclusion_flag(self):
        _, v, s = fixture()
        s["lifecycle"]["replacement_events"][0]["cost"] = None
        r = calculate_lifecycle(v, s)
        self.assertEqual(r["total_kg"], 310)
        self.assertIsNone(r["tco"])
        self.assertIn("replacement_event_costs", r["tco_missing"])
        s["lifecycle"]["maintenance_cost_includes_replacements"] = True
        self.assertEqual(calculate_lifecycle(v, s)["tco"], 1080)

    def test_cutoff_requires_sourced_zero_and_invalid_entries_reject(self):
        _, v, s = fixture()
        s["lifecycle"]["end_of_life"]["allocation_method"] = "cutoff"
        with self.assertRaisesRegex(ValueError, "cutoff"):
            calculate_lifecycle(v, s)
        s["lifecycle"]["end_of_life"]["recycling_credit_kg"]["value"] = 0
        for bad in (-1, math.nan, True):
            s["lifecycle"]["production"]["materials_kg"]["value"] = bad
            with self.assertRaises(ValueError):
                calculate_lifecycle(v, s)

    def test_lifespan_scales_profiles_not_explicit_event_distances(self):
        _, v, s = fixture()
        r = calculate_lifecycle(v, s, {"lifetime_years": .5})
        self.assertEqual(r["lifetime_km"], 500)
        self.assertEqual(r["lifecycle_breakdown_kg"]["replacements"], 0)
        self.assertEqual(r["excluded_replacement_events"][0]["distance_km"], 1000)

    def test_all_four_powertrains_both_markets_have_synthetic_inventories(self):
        for market in ("CN", "US"):
            data = load_dataset(market=market)
            result = compare_lifecycle(data, lang="en", units="us" if market == "US" else "metric")
            for row in result["rows"]:
                self.assertEqual(row["lifecycle"]["coverage"], "complete", row["scenario_id"])
                self.assertTrue(all(source["kind"] == "synthetic" for source in row["lifecycle"]["source_coverage"]))

    def test_export_manufacturing_matches_production_and_annual_modes_repeat(self):
        data = load_dataset(market="US")
        result = export_lifecycle_crossover(data, "epa-47500-operation", energy="electricity", reduction=1, lang="en")
        self.assertEqual(result["evaluation_years"], 15)
        self.assertEqual(len(result["stages"]), 30)
        self.assertAlmostEqual(result["stages"][0]["distance_km"], 6000 * 1.609344)
        self.assertEqual(result["stages"][0]["baseline_energy_per_100km"]["gasoline"], 0)
        self.assertEqual(result["stages"][1]["baseline_energy_per_100km"]["electricity"], 0)
        for side in ("baseline", "improved"):
            self.assertEqual(result[side]["manufacturing_kg"], sum(entry["value"] for entry in result[side]["lifecycle"]["production"].values()))
        self.assertEqual(result["improved"]["manufacturing_kg"] - result["baseline"]["manufacturing_kg"], 600)

    def test_missing_inventory_export_rejects(self):
        data, _, s = fixture()
        s["lifecycle"]["distribution_kg"] = None
        with self.assertRaisesRegex(ValueError, "distribution_kg"):
            export_lifecycle_crossover(data, s["id"])

    def test_near_lifetime_endpoint_does_not_apply_end_of_life(self):
        _, v, s = fixture()
        r = calculate_lifecycle(v, s, horizon_km=math.nextafter(2000., 0))
        self.assertFalse(r["end_of_life_applied"])
        self.assertEqual(r["lifecycle_breakdown_kg"]["recycling_credit"], 0)
        self.assertEqual(r["coverage"], "observation_period")

    def test_lifecycle_reduction_requires_matching_exclusions(self):
        data = load_dataset(market="US")
        next(s for s in data["scenarios"] if s["id"] == "epa-47243-operation")["lifecycle"]["excluded_processes"] = ["roads only"]
        rows = compare_lifecycle(data, ["epa-47343-operation", "epa-47243-operation"])["rows"]
        self.assertEqual(rows[1]["lifecycle_equal_service_baseline_id"], "epa-47243-operation")

    def test_zero_distance_event_and_missing_export_cost_flag_rejected(self):
        data, v, s = fixture()
        s["lifecycle"]["replacement_events"][0]["distance_km"] = 0
        with self.assertRaises(ValueError):
            calculate_lifecycle(v, s)
        s["lifecycle"]["replacement_events"][0]["distance_km"] = 1000
        del s["lifecycle"]["maintenance_cost_includes_replacements"]
        self.assertEqual(calculate_lifecycle(v, s)["total_kg"], 310)
        with self.assertRaisesRegex(ValueError, "maintenance_cost_includes_replacements"):
            export_lifecycle_crossover(data, s["id"])

    def test_canonical_inventory_distances_reject_mile_aliases(self):
        _, v, s = fixture()
        s["lifecycle"]["lifetime_mi"] = 1000
        with self.assertRaisesRegex(ValueError, "lifetime_mi"):
            calculate_lifecycle(v, s)
        del s["lifecycle"]["lifetime_mi"]
        s["lifecycle"]["replacement_events"][0]["distance_mi"] = 100
        with self.assertRaisesRegex(ValueError, "distance_mi"):
            calculate_lifecycle(v, s)

    def test_changed_energy_factor_requires_honest_source_metadata(self):
        data, v, s = fixture()
        s["lifecycle"]["energy_factors"] = {"0": {"gasoline": {"value": 5, "source_id": "nonexistent"}}}
        with self.assertRaisesRegex(ValueError, "source_id"):
            calculate_lifecycle(v, s, sources=data["sources"])
        with self.assertRaisesRegex(ValueError, "source_id"):
            export_lifecycle_crossover(data, s["id"])
        factor = s["lifecycle"]["energy_factors"]["0"]["gasoline"]
        factor.update(source="New explicit user assumption, not the original factor source", kind="user", year=2024, region="US")
        exported = export_lifecycle_crossover(data, s["id"])
        self.assertEqual(exported["stages"][0]["factors"]["gasoline"]["source"], factor["source"])
        self.assertNotIn("source_id", exported["stages"][0]["factors"]["gasoline"])
        self.assertEqual(exported["stages"][0]["factors"]["gasoline"]["value"], 5)

    def test_known_source_id_factor_override_is_marked_user_entered(self):
        data, _, s = fixture()
        s["lifecycle"]["energy_factors"] = {"0": {"gasoline": {"value": 5, "source_id": "us-assumptions"}}}
        result = export_lifecycle_crossover(data, s["id"])
        factor = result["stages"][0]["factors"]["gasoline"]
        self.assertEqual(factor["kind"], "user")
        self.assertIn("User-entered factor citing", factor["source"])

    def test_lifecycle_us_metric_display_invariance_including_split_factors(self):
        data, _, s = fixture()
        s["lifecycle"]["energy_factor_scope"] = "split"
        s["stages"][0]["factors"]["gasoline"].update(value=2, upstream_value=1, upstream_source="Synthetic upstream production")
        metric = compare_lifecycle(data, [s["id"]], lang="en", units="metric")["rows"][0]
        native = compare_lifecycle(data, [s["id"]], lang="en", units="us")["rows"][0]
        self.assertEqual(metric["lifecycle_total_kg"], native["lifecycle_total_kg"])
        self.assertEqual(native["lifecycle_total_kg"], 310)
        self.assertAlmostEqual(native["display"]["lifecycle_g_per_vehicle_distance"], metric["display"]["lifecycle_g_per_vehicle_distance"] * 1.609344)


if __name__ == "__main__":
    unittest.main()
