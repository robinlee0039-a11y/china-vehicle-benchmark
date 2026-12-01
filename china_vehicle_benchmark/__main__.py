"""Command line and a loopback-only local dashboard."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from .model import compare, export_csv, export_crossover, load_dataset, result_svg, validate_dataset
from .units import localize_error, overrides_from_display
from .lifecycle import compare_lifecycle, export_lifecycle_crossover


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def make_handler(dataset, *, default_lang="zh", default_market="CN"):
    web = Path(__file__).parent / "web"

    class Handler(BaseHTTPRequestHandler):
        def send(self, status, body, content_type="application/json; charset=utf-8"):
            if isinstance(body, str) and "application/json" in content_type:
                try:
                    error = json.loads(body)
                    if isinstance(error, dict) and "error" in error:
                        error["error"] = localize_error(error["error"], self.headers.get("X-Language", default_lang))
                        body = dump(error)
                except ValueError:
                    pass
            raw = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def trusted(self):
            port = self.server.server_address[1]
            return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}") and self.headers.get("Origin") in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}")

        def do_GET(self):
            if not self.trusted():
                return self.send(403, dump({"error": "仅接受本机来源"}))
            parsed = urlsplit(self.path)
            path = parsed.path
            query = parse_qs(parsed.query)
            market = query.get("market", [default_market])[0]
            lang = query.get("lang", [default_lang])[0]
            if path == "/api/demo":
                selected = dataset if market == default_market else load_dataset(market=market)
                return self.send(200, dump(selected))
            files = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"), "/lifecycle-ui.js": ("lifecycle-ui.js", "text/javascript; charset=utf-8"), "/style.css": ("style.css", "text/css; charset=utf-8")}
            if path in files:
                filename, mime = files[path]
                if path == "/":
                    filename = "index.en.html" if lang == "en" else "index.html"
                    html = (web / filename).read_text(encoding="utf-8").replace('name="default-market" content="CN"', f'name="default-market" content="{market if market in ("CN", "US") else default_market}"')
                    return self.send(200, html, mime)
                return self.send(200, (web / filename).read_bytes(), mime)
            self.send(404, dump({"error": "页面不存在"}))

        def do_POST(self):
            if not self.trusted():
                return self.send(403, dump({"error": "仅接受本机来源"}))
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                return self.send(415, dump({"error": "请使用 application/json"}))
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 4_000_000:
                    return self.send(413, dump({"error": "数据大小须在 1 至 4,000,000 字节之间"}))
                payload = json.loads(self.rfile.read(length))
                data = validate_dataset(payload.get("dataset", dataset))
                path = urlsplit(self.path).path
                if path == "/api/calculate":
                    ids = payload.get("scenario_ids")
                    if ids is not None and (not isinstance(ids, list) or not 1 <= len(ids) <= 4):
                        raise ValueError("每次请选择 1 至 4 个运行场景")
                    units = payload.get("units", "metric")
                    overrides = overrides_from_display(payload.get("overrides", {}), units) if payload.get("display_inputs") else payload.get("overrides")
                    calculator = compare_lifecycle if payload.get("analysis_basis") == "lifecycle" else compare
                    result = calculator(data, ids, overrides, lang=payload.get("lang", default_lang), units=units)
                    result["csv"] = export_csv(result)
                    result["svg"] = result_svg(result)
                    return self.send(200, dump(result))
                if path == "/api/crossover":
                    allowed = ("energy", "reduction", "manufacturing_delta", "manufacturing_baseline", "vehicle_count", "evaluation_years")
                    options = {k: v for k, v in payload.get("options", {}).items() if k in allowed}
                    exporter = export_lifecycle_crossover if payload.get("analysis_basis") == "lifecycle" else export_crossover
                    if payload.get("analysis_basis") == "lifecycle":
                        overrides = payload.get("overrides", {})
                        if payload.get("display_inputs"):
                            overrides = overrides_from_display({payload.get("scenario_id"): overrides}, payload.get("units", "metric"))[payload.get("scenario_id")]
                        options["overrides"] = overrides
                    return self.send(200, dump(exporter(data, payload.get("scenario_id"), lang=payload.get("lang", default_lang), **options)))
                if path == "/api/validate":
                    return self.send(200, dump({"configurations": len(data["vehicles"]), "scenarios": len(data["scenarios"])}))
                self.send(404, dump({"error": "接口不存在"}))
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                self.send(400, dump({"error": str(exc)}))

        def log_message(self, fmt, *args):
            pass

    return Handler


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if callable(getattr(stream, "reconfigure", None)):
            stream.reconfigure(encoding="utf-8")
    raw_args = list(argv) if argv is not None else sys.argv[1:]
    english = any(raw_args[i] == "--lang" and i + 1 < len(raw_args) and raw_args[i + 1] == "en" for i in range(len(raw_args)))
    caption = lambda zh, en: en if english else zh
    parser = argparse.ArgumentParser(description=caption("中国车型减碳与经济性分析（离线）", "Offline vehicle emissions and ownership-cost workbench"))
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help=caption("启动本机中文看板", "Start the loopback-only dashboard"))
    serve.add_argument("--data", type=Path)
    serve.add_argument("--port", type=int, default=8765)
    calc = sub.add_parser("compare", help=caption("导出比较结果", "Export comparison results"))
    calc.add_argument("--data", type=Path)
    calc.add_argument("--scenario", action="append", dest="scenarios")
    calc.add_argument("--out", type=Path, default=Path("results"))
    cross = sub.add_parser("crossover", help=caption("导出合成轻量化对照供单车工具计算", "Export a synthetic energy-saving counterfactual"))
    cross.add_argument("--data", type=Path)
    cross.add_argument("--scenario", default="sedan-home")
    cross.add_argument("--out", type=Path, default=Path("results/crossover.json"))
    cross.add_argument("--reduction", type=float, default=1)
    cross.add_argument("--energy", help=caption("改进能源；默认优先汽油，否则首个非零能源。reduction 单位为其原单位/100 km", "Energy to improve; defaults to gasoline or the first nonzero energy. Reduction uses canonical units/100 km."))
    cross.add_argument("--manufacturing-delta", type=float, default=600)
    cross.add_argument("--manufacturing-baseline", type=float, default=6000)
    cross.add_argument("--vehicle-count", type=int, default=10)
    cross.add_argument("--evaluation-years", type=float, default=5)
    check = sub.add_parser("validate", help=caption("核对本地数据结构", "Validate the local dataset structure"))
    check.add_argument("data", type=Path)
    for command in (serve, calc, cross, check):
        command.add_argument("--lang", choices=("zh", "en"), default="zh", help="Interface / output language")
        command.add_argument("--market", choices=("CN", "US"), default="CN", help="Dataset market, independent of language")
        command.add_argument("--units", choices=("metric", "us"), help="Display units; default follows market")
    for command in (calc, cross):
        command.add_argument("--analysis-basis", choices=("operating", "lifecycle"), default="operating")
        command.add_argument("--lifetime-years", type=float, help="Lifecycle lifetime years; default uses sourced scenario inventory")
        command.add_argument("--lifetime-km", type=float, help="Explicit lifecycle lifetime distance in canonical km")
    args = parser.parse_args(argv)
    try:
        data = load_dataset(args.data, market=args.market)
        if args.command == "validate":
            print(f"Valid: {len(data['vehicles'])} configurations, {len(data['scenarios'])} scenarios" if args.lang == "en" else f"有效：{len(data['vehicles'])} 个车型配置，{len(data['scenarios'])} 个运行场景")
        elif args.command == "serve":
            if not 1 <= args.port <= 65535:
                raise ValueError("port: 应在 1 至 65535 范围")
            server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(data, default_lang=args.lang, default_market=args.market))
            print(f"Local dashboard: http://127.0.0.1:{args.port}/?lang={args.lang}&market={args.market} (Ctrl+C to stop)" if args.lang == "en" else f"本机看板：http://127.0.0.1:{args.port}/?lang={args.lang}&market={args.market} （Ctrl+C 退出）", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
        elif args.command == "compare":
            ids = args.scenarios or [s["id"] for s in data["scenarios"]]
            life_override = {key: value for key, value in (("lifetime_years", args.lifetime_years), ("lifetime_km", args.lifetime_km)) if value is not None}
            calculator = compare_lifecycle if args.analysis_basis == "lifecycle" else compare
            result = calculator(data, args.scenarios, {sid: life_override for sid in ids}, lang=args.lang, units=args.units or ("us" if args.market == "US" else "metric"))
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "comparison.json").write_text(dump(result), encoding="utf-8")
            (args.out / "comparison.csv").write_text(export_csv(result), encoding="utf-8-sig", newline="")
            (args.out / "comparison.svg").write_text(result_svg(result), encoding="utf-8")
            print(f"Exported {result['configuration_count']} configurations / {result['scenario_count']} scenarios to {args.out}" if args.lang == "en" else f"已导出 {result['configuration_count']} 个配置、{result['scenario_count']} 个场景至 {args.out}")
        elif args.command == "crossover":
            scenario_id = "epa-47343-operation" if args.market == "US" and args.scenario == "sedan-home" else args.scenario
            options = dict(energy=args.energy, reduction=args.reduction, manufacturing_delta=args.manufacturing_delta,
                           manufacturing_baseline=args.manufacturing_baseline, vehicle_count=args.vehicle_count, lang=args.lang)
            if args.analysis_basis == "lifecycle":
                options["overrides"] = {key: value for key, value in (("lifetime_years", args.lifetime_years), ("lifetime_km", args.lifetime_km)) if value is not None}
                if "--evaluation-years" in raw_args:
                    options["evaluation_years"] = args.evaluation_years
                result = export_lifecycle_crossover(data, scenario_id, **options)
            else:
                result = export_crossover(data, scenario_id, evaluation_years=args.evaluation_years, **options)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(dump(result), encoding="utf-8")
            print(f"Exported synthetic counterfactual to {args.out}" if args.lang == "en" else f"已导出合成对照场景至 {args.out}")
    except (ValueError, OSError) as exc:
        parser.error(localize_error(str(exc), args.lang))


if __name__ == "__main__":
    main()
