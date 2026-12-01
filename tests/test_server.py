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


if __name__ == "__main__":
    unittest.main()
