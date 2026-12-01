import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from china_vehicle_benchmark.__main__ import make_handler
from china_vehicle_benchmark.model import load_dataset


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(load_dataset()))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def test_dashboard_and_local_assets(self):
        for path, mime in (("/", "text/html"), ("/app.js", "text/javascript"), ("/style.css", "text/css")):
            with urllib.request.urlopen(self.base + path) as r:
                self.assertEqual(r.status, 200)
                self.assertIn(mime, r.headers["Content-Type"])
                self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])

    def test_calculation_api(self):
        req = urllib.request.Request(self.base + "/api/calculate", json.dumps({"scenario_ids": ["sedan-home", "phev-sedan-home"]}).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            data = json.load(r)
            self.assertEqual(data["scenario_count"], 2)
            self.assertIn("sources_json", data["csv"])

    def test_other_origin_rejected(self):
        req = urllib.request.Request(self.base + "/api/calculate", b"{}", {"Content-Type": "application/json", "Origin": "https://example.com"})
        with self.assertRaises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req)
        self.assertEqual(err.exception.code, 403)

    def test_static_traversal_rejected(self):
        with self.assertRaises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(self.base + "/../LICENSE")
        self.assertEqual(err.exception.code, 404)

    def test_english_us_route_and_dataset(self):
        with urllib.request.urlopen(self.base + "/?lang=en&market=US") as r:
            html = r.read().decode("utf-8")
            self.assertIn('lang="en"', html)
            self.assertIn('name="default-market" content="US"', html)
        with urllib.request.urlopen(self.base + "/api/demo?market=US") as r:
            self.assertEqual(len(json.load(r)["vehicles"]), 36)

    def test_english_us_native_api_and_invalid_boolean(self):
        data = load_dataset(market="US")
        body = {"dataset": data, "scenario_ids": ["epa-47343-operation"], "lang": "en", "units": "us", "display_inputs": True, "overrides": {"epa-47343-operation": {"annual_distance": 12000, "prices": {"gasoline": 3.5}}}}
        req = urllib.request.Request(self.base + "/api/calculate", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Language": "en"})
        with urllib.request.urlopen(req) as r:
            row = json.load(r)["rows"][0]
            self.assertAlmostEqual(row["annual_energy_cost"], 12000 / 35 * 3.5)
            self.assertNotIn("tco_cny", row)
        body["overrides"]["epa-47343-operation"]["annual_distance"] = True
        req = urllib.request.Request(self.base + "/api/calculate", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Language": "en"})
        with self.assertRaises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(req)
        self.assertNotRegex(json.load(err.exception)["error"], r"[\u4e00-\u9fff]")

    def test_lifecycle_api_full_inventory_and_missing_total(self):
        data = load_dataset(market="US")
        sid = "epa-47343-operation"
        body = {"dataset": data, "scenario_ids": [sid], "analysis_basis": "lifecycle", "lang": "en", "units": "us"}
        req = urllib.request.Request(self.base + "/api/calculate", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Language": "en"})
        with urllib.request.urlopen(req) as r:
            result = json.load(r)
            self.assertEqual(result["analysis_basis"], "lifecycle")
            self.assertEqual(result["rows"][0]["lifecycle"]["coverage"], "complete")
            self.assertIn("lifecycle_json", result["csv"])
            self.assertIn("lifecycle within declared scope", result["svg"])
        scenario = next(s for s in data["scenarios"] if s["id"] == sid)
        scenario["lifecycle"]["production"]["materials_kg"] = None
        req = urllib.request.Request(self.base + "/api/calculate", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Language": "en"})
        with urllib.request.urlopen(req) as r:
            life = json.load(r)["rows"][0]["lifecycle"]
            self.assertIsNone(life["total_kg"])
            self.assertGreater(life["known_subtotal_kg"], 0)

    def test_lifecycle_crossover_api_full_period_and_paired_production(self):
        body = {"dataset": load_dataset(market="US"), "scenario_id": "epa-47500-operation", "analysis_basis": "lifecycle", "lang": "en", "options": {"energy": "electricity", "reduction": 1, "vehicle_count": 10}}
        req = urllib.request.Request(self.base + "/api/crossover", json.dumps(body).encode(), {"Content-Type": "application/json", "X-Language": "en"})
        with urllib.request.urlopen(req) as r:
            result = json.load(r)
            self.assertEqual(result["evaluation_years"], 15)
            self.assertEqual(len(result["stages"]), 30)
            for side in ("baseline", "improved"):
                self.assertEqual(result[side]["manufacturing_kg"], sum(item["value"] for item in result[side]["lifecycle"]["production"].values()))


if __name__ == "__main__":
    unittest.main()
