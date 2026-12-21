#!/usr/bin/env python3
"""
Reproducible multi-framework benchmark for rest-route-audit.

Generates a synthetic Laravel + Go + Rust (Axum) + NestJS + OpenAPI corpus in a
temporary directory (default: 400 files), seeds realistic clean and non-compliant
routes (REST-001/003/004/008), and measures wall-clock scan time with zero
external dependencies.

Usage:
    python3 scripts/benchmark.py
    python3 scripts/benchmark.py --files 1000
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "rest_route_audit.py"


def generate_laravel_file(idx: int) -> str:
    if idx % 10 == 0:
        return f"""<?php
Route::middleware('auth')->group(function (): void {{
    Route::get('/api/v1/legacy/items-{idx}/options', fn() => [])->name('api.v1.items.{idx}.options');
    Route::post('/api/web/v1/orders-{idx}/expand', fn() => [])->name('api.web.v1.orders.{idx}.expand');
}});
"""
    if idx % 10 == 1:
        return f"""<?php
Route::prefix('/api/web/v1')->group(function (): void {{
    Route::get('/getUsers-{idx}', fn() => []);
    Route::get('/items-{idx}/delete', fn() => []);
}});
"""
    return f"""<?php
Route::prefix('/api/web/v1')->group(function (): void {{
    Route::get('/catalog-{idx}/items', fn() => []);
    Route::post('/catalog-{idx}/items', fn() => []);
}});
"""


def generate_go_file(idx: int) -> str:
    if idx % 8 == 0:
        return f"""package routes
func Register{idx}(r chi.Router) {{
    r.Route("/api/v1/mobile", func(r chi.Router) {{
        r.Get("/visits-{idx}", listVisits)
    }})
    r.Get("/api/mobile/v1/sync-{idx}", syncHandler)
}}
"""
    return f"""package routes
func Register{idx}(r chi.Router) {{
    r.Route("/api/mobile/v1", func(r chi.Router) {{
        r.Get("/orders-{idx}", listOrders)
        r.Post("/orders-{idx}", createOrder)
    }})
}}
"""


def generate_rust_file(idx: int) -> str:
    path = f"/api/v1/web/reports-{idx}" if idx % 12 == 0 else f"/api/mobile/v1/reports-{idx}"
    return f"""use axum::{{routing::get, Router}};
pub fn router_{idx}() -> Router {{
    Router::new()
        .route("{path}", get(list_reports).post(create_report))
}}
"""


def generate_nestjs_file(idx: int) -> str:
    prefix = f"api/v1/customers-{idx}" if idx % 9 == 0 else f"api/web/v1/customers-{idx}"
    sub = "createOrder" if idx % 15 == 0 else ":id"
    return f"""@Controller('{prefix}')
export class Customers{idx}Controller {{
  @Get()
  findAll() {{}}

  @Post('{sub}')
  action() {{}}
}}
"""


def generate_openapi_file(idx: int) -> str:
    p1 = f"/api/v1/invoices-{idx}" if idx % 7 == 0 else f"/api/web/v1/invoices-{idx}"
    p2 = f"/api/web/v1/user_prefs_{idx}" if idx % 11 == 0 else f"/api/mobile/v1/invoices-{idx}"
    return f"""openapi: 3.1.0
info:
  title: Service {idx}
  version: 1.0.0
paths:
  {p1}:
    get:
      summary: List invoices
    post:
      summary: Create invoice
  {p2}:
    get:
      summary: Fetch invoice settings
"""


def run_timed(target: Path, extra_args: list[str] | None = None) -> tuple[float, dict]:
    cmd = [
        sys.executable,
        str(SCRIPT),
        str(target),
        "--api-only",
        "--channel-first",
        "--channels",
        "web,mobile",
        "--default-channel",
        "web",
        "--format",
        "json",
    ]
    if extra_args:
        cmd.extend(extra_args)
    start = time.perf_counter()
    proc = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.perf_counter() - start
    if proc.returncode not in (0, 1):
        raise RuntimeError(f"Benchmark failed (exit {proc.returncode}): {proc.stderr}")
    data = json.loads(proc.stdout)
    return elapsed, data["summary"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Multi-framework benchmark for rest-route-audit")
    parser.add_argument("--files", type=int, default=400, help="Total synthetic files to generate (default: 400)")
    args = parser.parse_args()

    per_stack = max(1, args.files // 5)
    total_files = per_stack * 5

    with tempfile.TemporaryDirectory(prefix="rest-route-bench-") as tmp:
        root = Path(tmp)
        dirs = {
            "laravel": root / "laravel",
            "go": root / "go",
            "rust": root / "rust",
            "nestjs": root / "nestjs",
            "openapi": root / "openapi",
        }
        for d in dirs.values():
            d.mkdir()

        for i in range(per_stack):
            (dirs["laravel"] / f"module_{i}.php").write_text(generate_laravel_file(i), encoding="utf-8")
            (dirs["go"] / f"routes_{i}.go").write_text(generate_go_file(i), encoding="utf-8")
            (dirs["rust"] / f"routes_{i}.rs").write_text(generate_rust_file(i), encoding="utf-8")
            (dirs["nestjs"] / f"ctrl_{i}.controller.ts").write_text(generate_nestjs_file(i), encoding="utf-8")
            (dirs["openapi"] / f"spec_{i}.yaml").write_text(generate_openapi_file(i), encoding="utf-8")

        cpus = os.cpu_count() or 1
        print(f"rest-route-audit benchmark | Python {platform.python_version()} | {platform.system()} ({cpus} CPUs)")
        print(f"Generated {total_files} files across Laravel/Go/Rust/NestJS/OpenAPI\n")

        t_lar, s_lar = run_timed(dirs["laravel"])
        print(f"- Laravel subset (--api-only --channel-first)")
        print(f"  files={per_stack} | time={t_lar:.2f}s | routes={s_lar['routes_scanned']} | errors={s_lar['errors']} | warnings={s_lar['warnings']}")

        t_oa, s_oa = run_timed(dirs["openapi"])
        print(f"- OpenAPI YAML subset (--api-only --channel-first)")
        print(f"  files={per_stack} | time={t_oa:.2f}s | routes={s_oa['routes_scanned']} | errors={s_oa['errors']} | warnings={s_oa['warnings']}")

        t_all, s_all = run_timed(root)
        print(f"- Full multi-framework corpus (--api-only --channel-first)")
        print(f"  files={total_files} | time={t_all:.2f}s | routes={s_all['routes_scanned']} | errors={s_all['errors']} | warnings={s_all['warnings']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
