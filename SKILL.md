---
name: rest-route-audit
description: >-
  Pragmatic Web/SSR and RESTful API route linter and channel-first versioning
  auditor (/api/{channel}/v{N}/*) for Laravel/Livewire, Rails, Next.js App
  Router, Django, FastAPI/Flask, Go, Rust (Axum/Actix), JS/TS
  (Express/Fastify/Hono/NestJS), Java/Kotlin (Spring Boot), C# (ASP.NET Core),
  OpenAPI/Swagger, and generic JSON (--stdin). Use whenever auditing Web or API
  routes, catching casing/verb/nesting/duplicate/shadowing bugs, migrating API
  paths to /api/web/v1/* or /api/mobile/v1/*, or before changing route contracts.
---

# Pragmatic Web & API Route Audit

Zero-dependency multi-framework static auditor for **both Web/SSR page routes and RESTful API endpoints**.

## Core Principles

1. **Web/SSR & API Dual-Mode**
   - Omit `--api-only` to audit **Web/SSR pages and API routes together**.
   - On non-`/api/*` routes (Laravel/Livewire, Inertia, Rails, Next.js, Django), standard form pages (`GET .../create`, `GET .../new`, `GET .../{id}/edit`) and browser root assets (`/favicon.ico`, `/robots.txt`, `/sitemap.xml`, `/manifest.json`) are allowed.
   - Anti-patterns (`GET /customers/delete/{id}`, `/getUsers`, `snake_case`, trailing slashes, excessive nesting, duplicates, and shadowing like `/{id}` registered before `/create`) are still flagged. `/api/*` routes remain 100% strict.
2. **Pragmatic REST (not dogmatic)**
   - CRUD resources use plural nouns + HTTP verbs (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`).
   - Non-CRUD actions on `POST` are allowed when explicit (`expand`, `search`, `export`, `import`, `verify`, `refresh`, `revoke`, `sync`, `login`, `logout`, `upload`, `uploads`).
   - Read-only UI helper sub-resources (such as `/options`, `/unread-count`, `/version`, `/status`) are valid nouns.
3. **Channel-First API Versioning (`/api/{channel}/v{N}/*`)**
   - Put the **client boundary (channel)** *before* the **API version**:
     - Good: `/api/web/v1/*`, `/api/mobile/v1/*`, `/api/public/v1/*`
     - Anti-pattern: `/api/v1/web/*`, `/api/v1/mobile/*`
   - Why: independent release cycles (mobile clients lag behind web), and reverse-proxy routing stays clean forever (`handle /api/mobile/* -> gateway` covers `v1`, `v2`, ...).

## Rule Catalog

| Rule | Severity | Scope | What it catches |
| :--- | :---: | :---: | :--- |
| `REST-001` | `error` | API | Channel-first violation (`/api/v1/web/*`, `/api/v1/*`) when `--channel-first` is enabled |
| `REST-002` | `warning` | API | Missing version segment (`v{N}`) on `/api/*` |
| `REST-003` | `error` | Web + API | CRUD verb in path (`getUsers`, `create-order`, `/delete/{id}`); pragmatic `POST` actions & web `GET` `create`/`new`/`edit` pages allowed |
| `REST-004` | `warning` | Web + API | Non-`kebab-case` static segment (`camelCase`, `snake_case`, uppercase) |
| `REST-005` | `warning` | Web + API | Trailing slash or double slash (`//`) |
| `REST-006` | `warning` | Web + API | File extension in route path (`.json`, `.xml`, `.php`, `.html`); standard browser root files allowed on web routes |
| `REST-007` | `warning` | Web + API | Excessive nesting (`> --max-depth` resource segments or `> 2` path params) |
| `REST-008` | `error` | Web + API | Unsafe `GET` used for mutating action (`delete`, `create`, `update`, `expand`, `sync`, etc.); web `GET` `create`/`new`/`edit` pages allowed |
| `REST-009` | `error` | Web + API | Duplicate route `(method, normalized_path)` across all scanned targets |
| `REST-010` | `info` | Web + API | Static route shadowed by an earlier parameterized sibling in the same file (e.g., `/{id}` before `/create` or `/options`) |

## Detection Workflow

Run `scripts/rest_route_audit.py` (or `rest-route-audit` if installed):

```bash
# 1. Audit BOTH Web/SSR pages and API routes (Web-Aware mode, excluding tests)
python3 scripts/rest_route_audit.py routes/ crates/ --prod-only --channel-first --channels web,mobile --default-channel web

# 2. Audit API routes only with channel-first migration table
python3 scripts/rest_route_audit.py routes/ --api-only --channel-first --channels web,mobile --default-channel web --inventory --format markdown

# 3. Pre-commit check on changed files only (or compare branch against main)
python3 scripts/rest_route_audit.py . --channel-first --diff
python3 scripts/rest_route_audit.py routes/ openapi.yaml --channel-first --diff main

# 4. Strict CI gate (fails on warnings too)
python3 scripts/rest_route_audit.py . --prod-only --channel-first --strict --format json

# 5. Universal stdin mode (works with ANY framework that dumps routes as JSON)
php artisan route:list --json | python3 scripts/rest_route_audit.py --stdin --channel-first --inventory

# 6. OpenAPI / Swagger spec (JSON or YAML)
python3 scripts/rest_route_audit.py openapi.yaml --api-only --channel-first --format markdown

# 7. Custom config file (.rest-route-audit.json)
python3 scripts/rest_route_audit.py . --config .rest-route-audit.json
```

## Safe Route Migration Loop

1. **Audit**: run `rest_route_audit.py --channel-first --inventory --format markdown` to list every route and its target path.
2. **Find callers**: grep views/templates, JS/TS clients, PHP/Go/Rust callers, tests, OpenAPI specs, and reverse-proxy configs (`Caddyfile`, `nginx.conf`) for every old path or route name.
3. **Update atomically**: migrate route definitions, callers, proxy matchers, and tests together in one cohesive change.
4. **Re-audit & verify**: re-run `rest_route_audit.py` expecting `0` errors (and run the project's test suite).
