---
name: rest-route-audit
description: >-
  Pragmatic RESTful API route linter and channel-first versioning auditor
  (/api/{channel}/v{N}/*) for OpenAPI/Swagger, generic JSON (--stdin, e.g.
  php artisan route:list --json), Laravel, Go, Rust (Axum/Actix), JS/TS
  (Express/Fastify/Hono/NestJS/Next.js App Router), Python (FastAPI/Flask/Django),
  Java/Kotlin (Spring Boot), C# (ASP.NET Core), and Ruby on Rails. Use whenever
  auditing API routes, migrating paths to /api/web/v1/* or /api/mobile/v1/*,
  checking for verbs/casing/nesting/duplicates/shadowing, or before changing
  API route contracts.
---

# Pragmatic RESTful Route & Channel-First Versioning Audit

Zero-dependency multi-framework static auditor for RESTful API paths and BFF/gateway versioning boundaries.

## Core Principles

1. **Channel-First Versioning (`/api/{channel}/v{N}/*`)**
   - Put the **client boundary (channel)** *before* the **API version**:
     - Good: `/api/web/v1/*`, `/api/mobile/v1/*`, `/api/public/v1/*`
     - Anti-pattern: `/api/v1/web/*`, `/api/v1/mobile/*`
   - Why: independent release cycles (mobile clients lag behind web), and reverse-proxy routing stays clean forever (`handle /api/mobile/* -> gateway` covers `v1`, `v2`, ...).
2. **Pragmatic REST (not dogmatic)**
   - CRUD resources use plural nouns + HTTP verbs (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`).
   - Non-CRUD actions on `POST` are allowed when explicit (`expand`, `search`, `export`, `import`, `verify`, `refresh`, `revoke`, `sync`, `login`, `logout`, `upload`, `uploads`).
   - Read-only UI helper sub-resources (such as `/options`, `/unread-count`, `/version`, `/status`) are valid nouns.
3. **Web-Aware Mode (non-`/api/*` routes)**
   - Omit `--api-only` to audit Web/SSR pages alongside API routes (e.g., Laravel/Livewire, Rails, Next.js).
   - Standard form pages (`GET .../create`, `GET .../new`, `GET .../{id}/edit`) and browser root assets (`/favicon.ico`, `/robots.txt`, `/sitemap.xml`, `/manifest.json`) are allowed on non-`/api/*` paths.
   - Anti-patterns (`GET /customers/delete/{id}`, `/getUsers`, `snake_case`, trailing slashes, excessive nesting, duplicates, and shadowing like `/{id}` before `/create`) are still flagged, while `/api/*` stays 100% strict.

## Rule Catalog

| Rule | Severity | What it catches |
| :--- | :---: | :--- |
| `REST-001` | `error` | Channel-first violation (`/api/v1/web/*`, `/api/v1/*`) when `--channel-first` is enabled |
| `REST-002` | `warning` | Missing version segment (`v{N}`) on `/api/*` |
| `REST-003` | `error` | CRUD verb in path (`getUsers`, `create-order`, `/delete/{id}`); pragmatic `POST` actions allowed |
| `REST-004` | `warning` | Non-`kebab-case` static segment (`camelCase`, `snake_case`, uppercase) |
| `REST-005` | `warning` | Trailing slash or double slash (`//`) |
| `REST-006` | `warning` | File extension in API path (`.json`, `.xml`, `.php`, `.html`) |
| `REST-007` | `warning` | Excessive nesting (`> --max-depth` resource segments or `> 2` path params) |
| `REST-008` | `error` | Unsafe `GET` used for mutating action (`delete`, `create`, `update`, `expand`, `sync`, etc.) |
| `REST-009` | `error` | Duplicate route `(method, normalized_path)` |
| `REST-010` | `info` | Static route shadowed by an earlier parameterized sibling in the same file |

## Detection Workflow

Run `scripts/rest_route_audit.py` (or `rest-route-audit` if installed):

```bash
# 1. Audit API routes with channel-first versioning and migration table
python3 scripts/rest_route_audit.py routes/ --api-only --channel-first --channels web,mobile --default-channel web --inventory --format markdown

# 1b. Audit BOTH Web/SSR pages and API routes (Web-Aware mode)
python3 scripts/rest_route_audit.py routes/ --channel-first --channels web,mobile --default-channel web

# 2. Pre-commit check on changed files only (or compare branch against main)
python3 scripts/rest_route_audit.py . --api-only --channel-first --diff
python3 scripts/rest_route_audit.py routes/ openapi.yaml --api-only --channel-first --diff main

# 3. Strict CI gate (fails on warnings too)
python3 scripts/rest_route_audit.py . --api-only --channel-first --strict --format json

# 4. Universal stdin mode (works with ANY framework that dumps routes as JSON)
php artisan route:list --json | python3 scripts/rest_route_audit.py --stdin --api-only --channel-first --inventory

# 5. OpenAPI / Swagger spec (JSON or YAML)
python3 scripts/rest_route_audit.py openapi.yaml --api-only --channel-first --format markdown

# 6. Custom config file (.rest-route-audit.json)
python3 scripts/rest_route_audit.py . --config .rest-route-audit.json
```

## Safe Route Migration Loop

1. **Audit**: run `rest_route_audit.py --api-only --channel-first --inventory --format markdown` to list every route and its target path.
2. **Find callers**: grep views/templates, JS/TS clients, PHP/Go/Rust callers, tests, OpenAPI specs, and reverse-proxy configs (`Caddyfile`, `nginx.conf`) for every old prefix.
3. **Update atomically**: migrate route definitions, callers, proxy matchers, and tests together in one cohesive change.
4. **Re-audit & verify**: re-run `rest_route_audit.py` expecting `0` errors (and run the project's test suite).
