import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import rest_route_audit as rra  # noqa: E402


class ExtractorTests(unittest.TestCase):
    def test_laravel_extractor_prefix_and_multiline_name(self):
        code = """<?php
Route::middleware('astron.auth')->group(function (): void {
    Route::livewire('/dashboard', 'pages::dashboard.index')->name('dashboard');
    Route::get('/api/v1/sales/customers/options', function () {
        return response()->json(['url' => '/not/{a}/route']);
    })->name('api.customers.options');

    Route::prefix('/api/web/v1')->group(function (): void {
        Route::post('items/{id}', [ItemController::class, 'store'])->name('items.store');
        Route::match(['get', 'head'], '/health', fn() => 'ok');
    });
});
"""
        routes = rra.extract_laravel_routes("routes/test.php", code)
        summary = [(r.method, r.path, r.route_name, r.is_page) for r in routes]
        self.assertIn(("GET", "/dashboard", "dashboard", True), summary)
        self.assertIn(("GET", "/api/v1/sales/customers/options", "api.customers.options", False), summary)
        self.assertIn(("POST", "/api/web/v1/items/{id}", "items.store", False), summary)
        self.assertIn(("GET", "/api/web/v1/health", None, False), summary)
        self.assertIn(("HEAD", "/api/web/v1/health", None, False), summary)

    def test_go_extractor(self):
        code = """package main
func register(r chi.Router) {
    r.Route("/api/mobile/v1", func(r chi.Router) {
        r.Get("/visits", listVisits)
        r.POST("/uploads", uploadPhoto)
    })
    http.HandleFunc("GET /api/v1/ping", ping)
}
"""
        routes = rra.extract_go_routes("routes.go", code)
        summary = [(r.method, r.path) for r in routes]
        self.assertIn(("GET", "/api/mobile/v1/visits"), summary)
        self.assertIn(("POST", "/api/mobile/v1/uploads"), summary)
        self.assertIn(("GET", "/api/v1/ping"), summary)

    def test_rust_extractor_axum_and_actix(self):
        code = """
#[get("/api/mobile/v1/status")]
async fn status() {}

fn router() -> Router {
    Router::new()
        .route("/api/mobile/v1/orders", get(list_orders).post(create_order))
}
"""
        routes = rra.extract_rust_routes("routes.rs", code)
        summary = [(r.method, r.path) for r in routes]
        self.assertIn(("GET", "/api/mobile/v1/status"), summary)
        self.assertIn(("GET", "/api/mobile/v1/orders"), summary)
        self.assertIn(("POST", "/api/mobile/v1/orders"), summary)

    def test_js_extractor(self):
        code = """
app.get('/api/web/v1/users', handler);
router.post("/api/v1/getOrders", createOrder);
"""
        routes = rra.extract_js_routes("routes.ts", code)
        summary = [(r.method, r.path) for r in routes]
        self.assertEqual(summary, [("GET", "/api/web/v1/users"), ("POST", "/api/v1/getOrders")])

    def test_python_extractor(self):
        code = """
@router.get("/api/web/v1/items")
def list_items():
    pass

@app.route("/api/v1/items/<id>", methods=["GET", "DELETE"])
def item_detail(id):
    pass
"""
        routes = rra.extract_python_routes("routes.py", code)
        summary = [(r.method, r.path) for r in routes]
        self.assertEqual(
            summary,
            [
                ("GET", "/api/web/v1/items"),
                ("GET", "/api/v1/items/<id>"),
                ("DELETE", "/api/v1/items/<id>"),
            ],
        )

    def test_django_extractor(self):
        code = """
from django.urls import path, re_path
urlpatterns = [
    path('api/web/v1/items/', list_items),
    re_path(r'^api/v1/orders/(?P<id>[0-9]+)/$', order_detail),
]
"""
        routes = rra.extract_python_routes("urls.py", code)
        summary = [(r.method, r.path, r.framework) for r in routes]
        self.assertIn(("ANY", "/api/web/v1/items/", "django"), summary)
        self.assertIn(("ANY", "/api/v1/orders/(?P<id>[0-9]+)/", "django"), summary)

    def test_nestjs_extractor(self):
        code = """
@Controller('api/web/v1/users')
export class UsersController {
  @Get()
  findAll() {}

  @Post(':id/expand')
  expand() {}
}
"""
        routes = rra.extract_js_routes("users.controller.ts", code)
        summary = [(r.method, r.path, r.framework) for r in routes]
        self.assertEqual(
            summary,
            [
                ("GET", "/api/web/v1/users", "nestjs"),
                ("POST", "/api/web/v1/users/:id/expand", "nestjs"),
            ],
        )

    def test_nextjs_app_router_extractor(self):
        code = """
export async function GET() { return new Response('ok'); }
export const PATCH = async () => new Response('ok');
"""
        full_path = Path("/repo/src/app/(portal)/api/web/v1/items/[id]/route.ts")
        routes = rra.extract_js_routes("route.ts", code, full_path=full_path)
        summary = [(r.method, r.path, r.framework) for r in routes]
        self.assertEqual(
            summary,
            [
                ("GET", "/api/web/v1/items/{id}", "nextjs"),
                ("PATCH", "/api/web/v1/items/{id}", "nextjs"),
            ],
        )

    def test_spring_boot_java_and_kotlin_extractor(self):
        java_code = """
@RestController
@RequestMapping("/api/web/v1/orders")
public class OrderController {
    @GetMapping("/{id}")
    public Order getOrder() { return null; }

    @PostMapping
    public Order createOrder() { return null; }

    @RequestMapping(path = "/status", method = RequestMethod.GET)
    public String status() { return "ok"; }
}
"""
        routes = rra.extract_spring_routes("OrderController.java", java_code)
        summary = [(r.method, r.path) for r in routes]
        self.assertEqual(
            summary,
            [
                ("GET", "/api/web/v1/orders/{id}"),
                ("POST", "/api/web/v1/orders"),
                ("GET", "/api/web/v1/orders/status"),
            ],
        )

    def test_aspnet_controller_and_minimal_api_extractor(self):
        controller_code = """
[ApiController]
[Route("api/web/v1/[controller]")]
public class SalesOrdersController : ControllerBase {
    [HttpGet("{id}")]
    public IActionResult Get(int id) => Ok();

    [HttpPost]
    public IActionResult Create() => Ok();
}
"""
        minimal_code = """
var api = app.MapGroup("/api/mobile/v1");
api.MapGet("/visits", () => Results.Ok());
api.MapPost("/uploads", () => Results.Ok());
"""
        ctrl_routes = rra.extract_aspnet_routes("SalesOrdersController.cs", controller_code)
        self.assertEqual(
            [(r.method, r.path) for r in ctrl_routes],
            [
                ("GET", "/api/web/v1/sales-orders/{id}"),
                ("POST", "/api/web/v1/sales-orders"),
            ],
        )
        min_routes = rra.extract_aspnet_routes("Program.cs", minimal_code)
        self.assertEqual(
            [(r.method, r.path) for r in min_routes],
            [
                ("GET", "/api/mobile/v1/visits"),
                ("POST", "/api/mobile/v1/uploads"),
            ],
        )

    def test_rails_extractor(self):
        code = """
Rails.application.routes.draw do
  namespace :api do
    namespace :web do
      namespace :v1 do
        resources :items
        post '/maps/expand', to: 'maps#expand'
      end
    end
  end
end
"""
        routes = rra.extract_rails_routes("config/routes.rb", code)
        summary = [(r.method, r.path) for r in routes]
        self.assertEqual(
            summary,
            [
                ("RESOURCE", "/api/web/v1/items"),
                ("POST", "/api/web/v1/maps/expand"),
            ],
        )

    def test_openapi_json_and_yaml_and_ignores_non_openapi(self):
        openapi_json = json.dumps(
            {
                "openapi": "3.1.0",
                "paths": {
                    "/api/web/v1/items": {"get": {}, "post": {}},
                    "/api/v1/legacy": {"delete": {}},
                },
            }
        )
        routes = rra.extract_openapi_json("openapi.json", openapi_json)
        self.assertEqual(
            [(r.method, r.path) for r in routes],
            [
                ("GET", "/api/web/v1/items"),
                ("POST", "/api/web/v1/items"),
                ("DELETE", "/api/v1/legacy"),
            ],
        )

        openapi_yaml = """
openapi: 3.0.3
info:
  title: Demo
paths:
  /api/web/v1/users:
    get:
      responses:
        '200':
          description: ok
    post:
      summary: create
  '/api/mobile/v1/visits':
    get:
      summary: list
components:
  schemas:
    User: {}
"""
        yroutes = rra.extract_openapi_yaml("openapi.yaml", openapi_yaml)
        self.assertEqual(
            [(r.method, r.path) for r in yroutes],
            [
                ("GET", "/api/web/v1/users"),
                ("POST", "/api/web/v1/users"),
                ("GET", "/api/mobile/v1/visits"),
            ],
        )

        self.assertEqual(rra.extract_openapi_json("package.json", '{"name":"app","dependencies":{}}'), [])
        self.assertEqual(rra.extract_openapi_yaml("docker-compose.yml", "services:\n  web:\n    image: nginx\n"), [])

    def test_generic_json_and_stdin_dedups_get_head(self):
        payload = json.dumps(
            [
                {"method": "GET|HEAD", "uri": "api/v1/items", "name": "api.items.index"},
                {"method": "POST", "path": "/api/web/v1/items", "file": "routes.php", "line": 12},
            ]
        )
        cfg = rra.AuditConfig(api_only=True, channel_first=True, channels=("web", "mobile"))
        routes, findings = rra.run_audit_stdin(payload, cfg)
        self.assertEqual(
            [(r.method, r.path, r.route_name) for r in routes],
            [
                ("GET", "/api/v1/items", "api.items.index"),
                ("POST", "/api/web/v1/items", None),
            ],
        )
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "REST-001")


class RuleEngineTests(unittest.TestCase):
    def _audit(self, entries, **cfg_kwargs):
        cfg = rra.AuditConfig(**cfg_kwargs)
        return rra.audit_routes(entries, cfg)

    def test_rest_001_channel_first(self):
        entries = [
            rra.RouteEntry("a.php", 1, "GET", "/api/v1/web/items", "laravel"),
            rra.RouteEntry("a.php", 2, "GET", "/api/v1/mobile/visits", "laravel"),
            rra.RouteEntry("a.php", 3, "GET", "/api/v1/items", "laravel"),
            rra.RouteEntry("a.php", 4, "GET", "/api/web/v1/items", "laravel"),
        ]
        findings = self._audit(entries, channel_first=True, channels=("web", "mobile"), default_channel="web")
        rest001 = [f for f in findings if f.rule_id == "REST-001"]
        self.assertEqual(len(rest001), 3)
        self.assertEqual(rest001[0].suggestion, "/api/web/v1/items")
        self.assertEqual(rest001[1].suggestion, "/api/mobile/v1/visits")
        self.assertEqual(rest001[2].suggestion, "/api/web/v1/items")
        self.assertIsNone(entries[3].suggested_path)

    def test_rest_002_missing_version(self):
        entries = [rra.RouteEntry("a.php", 1, "GET", "/api/web/items", "laravel")]
        findings = self._audit(entries, channel_first=True)
        ids = {f.rule_id for f in findings}
        self.assertIn("REST-002", ids)
        self.assertEqual(entries[0].suggested_path, "/api/web/v1/items")

    def test_rest_003_and_rest_008_pragmatic_post_vs_unsafe_get(self):
        entries = [
            rra.RouteEntry("a.php", 1, "POST", "/api/web/v1/sales/customers/maps/expand", "laravel"),
            rra.RouteEntry("a.php", 2, "GET", "/api/web/v1/sales/customers/maps/expand", "laravel"),
            rra.RouteEntry("a.php", 3, "GET", "/api/web/v1/getUsers", "laravel"),
            rra.RouteEntry("a.php", 4, "POST", "/api/web/v1/create-order", "laravel"),
            rra.RouteEntry("a.php", 5, "GET", "/api/web/v1/settings/status", "laravel"),
        ]
        findings = self._audit(entries, channel_first=True)
        by_line = {}
        for f in findings:
            by_line.setdefault(f.line, set()).add(f.rule_id)

        self.assertNotIn(1, by_line)  # POST expand is allowed
        self.assertIn("REST-008", by_line[2])  # GET expand is unsafe
        self.assertIn("REST-003", by_line[3])  # getUsers verb
        self.assertIn("REST-004", by_line[3])  # camelCase
        self.assertIn("REST-003", by_line[4])  # create-order verb
        self.assertNotIn(5, by_line)  # "settings" must NOT match "set"

    def test_rest_004_005_006_007(self):
        entries = [
            rra.RouteEntry("a.php", 1, "GET", "/api/web/v1/user_profiles//", "laravel"),
            rra.RouteEntry("a.php", 2, "GET", "/api/web/v1/items.json", "laravel"),
            rra.RouteEntry("a.php", 3, "GET", "/api/web/v1/a/{x}/b/{y}/c/{z}", "laravel"),
        ]
        findings = self._audit(entries, channel_first=True, max_depth=5)
        ids = {f.rule_id for f in findings}
        self.assertIn("REST-004", ids)
        self.assertIn("REST-005", ids)
        self.assertIn("REST-006", ids)
        self.assertIn("REST-007", ids)

    def test_rest_009_duplicate_and_rest_010_shadowing(self):
        entries = [
            rra.RouteEntry("a.php", 1, "GET", "/api/web/v1/items/{id}", "laravel"),
            rra.RouteEntry("a.php", 2, "GET", "/api/web/v1/items/options", "laravel"),
            rra.RouteEntry("b.php", 5, "GET", "/api/web/v1/items/{itemId}", "laravel"),
        ]
        findings = self._audit(entries, channel_first=True)
        by_rule = {f.rule_id: f for f in findings}
        self.assertIn("REST-010", by_rule)
        self.assertEqual(by_rule["REST-010"].line, 2)
        self.assertIn("REST-009", by_rule)
        self.assertEqual(by_rule["REST-009"].line, 5)

    def test_web_aware_non_api_routes(self):
        entries = [
            # Valid web/SSR routes & browser root assets
            rra.RouteEntry("web.php", 1, "GET", "/sales/customers/create", "laravel", is_page=True),
            rra.RouteEntry("web.php", 2, "GET", "/sales/customers/{id}/edit", "laravel", is_page=True),
            rra.RouteEntry("web.php", 3, "GET", "/items/new", "laravel", is_page=True),
            rra.RouteEntry("web.php", 4, "GET", "/favicon.ico", "laravel"),
            rra.RouteEntry("web.php", 5, "GET", "/sitemap.xml", "laravel"),
            # Still flagged on web routes
            rra.RouteEntry("web.php", 6, "GET", "/sales/customers/delete/{id}", "laravel"),
            rra.RouteEntry("web.php", 7, "GET", "/getUsers", "laravel"),
            rra.RouteEntry("web.php", 8, "GET", "/user_profiles", "laravel"),
            # Route shadowing on web routes
            rra.RouteEntry("web.php", 9, "GET", "/sales/orders/{id}", "laravel", is_page=True),
            rra.RouteEntry("web.php", 10, "GET", "/sales/orders/create", "laravel", is_page=True),
            # Strict mode MUST still apply to /api/*
            rra.RouteEntry("api.php", 11, "GET", "/api/web/v1/customers/create", "laravel"),
            rra.RouteEntry("api.php", 12, "GET", "/api/web/v1/customers/{id}/edit", "laravel"),
        ]
        findings = self._audit(entries, channel_first=True)
        by_line = {}
        for f in findings:
            by_line.setdefault(f.line, set()).add(f.rule_id)

        for ok_line in (1, 2, 3, 4, 5):
            self.assertNotIn(ok_line, by_line, f"Expected no findings on line {ok_line}, got {by_line.get(ok_line)}")

        self.assertIn("REST-003", by_line[6])
        self.assertIn("REST-008", by_line[6])
        self.assertIn("REST-003", by_line[7])
        self.assertIn("REST-004", by_line[7])
        self.assertIn("REST-004", by_line[8])
        self.assertIn("REST-010", by_line[10])
        self.assertIn("REST-003", by_line[11])
        self.assertIn("REST-008", by_line[11])
        self.assertIn("REST-003", by_line[12])
        self.assertIn("REST-008", by_line[12])


class CliAndFormatTests(unittest.TestCase):
    def test_api_only_and_output_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "web.php"
            p.write_text(
                """<?php
Route::livewire('/sales/customers', 'pages::sales.customers.index')->name('customers.index');
Route::get('/api/v1/customers/options', fn() => [])->name('api.customers.options');
""",
                encoding="utf-8",
            )
            cfg = rra.AuditConfig(api_only=True, channel_first=True, channels=("web", "mobile"))
            routes, findings = rra.run_audit(Path(tmp), cfg)
            self.assertEqual(len(routes), 1)
            self.assertEqual(routes[0].suggested_path, "/api/web/v1/customers/options")

            txt = rra.format_text(routes, findings, show_inventory=True)
            self.assertIn("/api/v1/customers/options -> /api/web/v1/customers/options", txt)

            md = rra.format_markdown(routes, findings, show_inventory=True)
            self.assertIn("## Route Inventory", md)
            self.assertIn("`REST-001`", md)

            js = json.loads(rra.format_json(routes, findings, show_inventory=True))
            self.assertEqual(js["summary"]["routes_scanned"], 1)
            self.assertEqual(js["summary"]["errors"], 1)
            self.assertEqual(js["routes"][0]["suggested_path"], "/api/web/v1/customers/options")

    def test_multi_target_cross_duplicate_and_diff_ref_parsing(self):
        with tempfile.TemporaryDirectory() as tmp:
            dir_a = Path(tmp) / "svc-a"
            dir_b = Path(tmp) / "svc-b"
            dir_a.mkdir()
            dir_b.mkdir()
            (dir_a / "routes.php").write_text(
                "<?php\nRoute::get('/api/web/v1/orders', fn() => []);\n",
                encoding="utf-8",
            )
            (dir_b / "routes.go").write_text(
                'package main\nfunc r(x Router) { x.Get("/api/web/v1/orders", fn) }\n',
                encoding="utf-8",
            )
            cfg = rra.AuditConfig(api_only=True, channel_first=True, channels=("web", "mobile"))
            routes, findings = rra.run_audit_many([dir_a, dir_b], cfg)
            self.assertEqual(len(routes), 2)
            self.assertTrue(any(f.rule_id == "REST-009" for f in findings))

        args_no_ref = rra.parse_args(["routes/", "--diff"])
        self.assertEqual(args_no_ref.targets, ["routes/"])
        self.assertEqual(args_no_ref.diff, "")

        args_with_ref = rra.parse_args(["routes/", "openapi.yaml", "--diff", "main"])
        self.assertEqual(args_with_ref.targets, ["routes/", "openapi.yaml"])
        self.assertEqual(args_with_ref.diff, "main")

        args_no_diff = rra.parse_args(["routes/"])
        self.assertIsNone(args_no_diff.diff)

    def test_prod_only_skips_test_files_dirs_and_rust_cfg_test(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            (root / "routes.php").write_text(
                "<?php\nRoute::get('/api/web/v1/items', fn() => []);\n",
                encoding="utf-8",
            )
            (root / "tests" / "FeatureTest.php").write_text(
                "<?php\nRoute::get('/api/web/v1/items', fn() => []);\n",
                encoding="utf-8",
            )
            (root / "routes_test.go").write_text(
                'package main\nfunc t(r Router) { r.Get("/api/web/v1/items", fn) }\n',
                encoding="utf-8",
            )
            (root / "app.test.ts").write_text(
                "app.get('/api/web/v1/items', handler);\n",
                encoding="utf-8",
            )
            (root / "app.rs").write_text(
                """
pub fn router() -> Router {
    Router::new().route("/healthz", get(healthz_http))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[tokio::test]
    async fn healthz_works() {
        let app = Router::new().route("/healthz", get(healthz_http));
    }
}
""",
                encoding="utf-8",
            )
            cfg = rra.AuditConfig(prod_only=True, channel_first=True, channels=("web", "mobile"))
            routes, findings = rra.run_audit(root, cfg)
            self.assertEqual(
                sorted((r.method, r.path) for r in routes),
                [("GET", "/api/web/v1/items"), ("GET", "/healthz")],
            )
            self.assertEqual(findings, [])

    def test_grpc_connect_paths_auto_skipped(self):
        entries = [
            rra.RouteEntry("connect.rs", 1, "POST", "/astron.common.v1.HealthService/Check", "rust"),
            rra.RouteEntry("grpc.rs", 2, "POST", "/grpc.health.v1.Health/Check", "rust"),
            rra.RouteEntry("api.php", 3, "GET", "/api/web/v1/items.json", "laravel"),
        ]
        cfg = rra.AuditConfig(channel_first=True)
        filtered = rra.filter_routes(entries, cfg)
        self.assertEqual([r.path for r in filtered], ["/api/web/v1/items.json"])
        findings = rra.audit_routes(filtered, cfg)
        self.assertTrue(any(f.rule_id == "REST-006" for f in findings))


if __name__ == "__main__":
    unittest.main()
