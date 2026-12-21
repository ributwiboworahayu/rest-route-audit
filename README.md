# rest-route-audit

Zero-dependency pragmatic RESTful API route linter and **channel-first versioning** auditor — usable both as a standalone CLI / CI gate and as an AI coding agent skill (`SKILL.md`).

## Why `rest-route-audit`?

Generic REST cheat sheets are easy to ignore. `rest-route-audit` deterministically scans real route files across 5 ecosystems with **no external dependencies**, checks pragmatic REST conventions, and catches versioning mistakes before they harden into breaking contracts.

### Supported Frameworks & Formats

| Ecosystem | Extensions | Supported Patterns |
| :--- | :--- | :--- |
| **OpenAPI / Swagger** | `.json`, `.yaml`, `.yml` | Auto-detected specs with `openapi:` / `swagger:` and `paths:` (non-OpenAPI JSON/YAML files are ignored in `auto` mode) |
| **Generic JSON / `--stdin`** | `--stdin` or `--framework json` | Any JSON array or `{"routes": [...]}` dump (including `php artisan route:list --json`, deduplicating `GET\|HEAD`) |
| **Laravel (PHP)** | `.php` | `Route::get/post/put/patch/delete/options/any/match/apiResource/resource/livewire`, `Route::prefix(...)->group(...)`, `Route::group(['prefix' => ...])`, chained `->name(...)` |
| **Go** | `.go` | Chi / Gin / Echo / Fiber `.Get/.Post/.GET/.POST/...` + `.Route`/`.Group` prefixes, `http.HandleFunc("METHOD /path", ...)` |
| **Rust** | `.rs` | Axum `.route("/path", get(...).post(...))`, Actix `#[get("/path")]` |
| **JS / TS** | `.js`, `.ts`, `.mjs`, `.cjs`, `.mts` | Express / Fastify / Hono `.get/.post/...`, **NestJS** `@Controller`/`@Get`/`@Post`, **Next.js App Router** `app/**/route.ts` |
| **Python** | `.py` | FastAPI `@app.get`/`@router.post`, Flask `@app.route(..., methods=[...])`, **Django** `urlpatterns` (`path`/`re_path`) |
| **Java / Kotlin** | `.java`, `.kt` | **Spring Boot** `@RequestMapping`, `@GetMapping`/`@PostMapping`/`@PutMapping`/`@PatchMapping`/`@DeleteMapping` |
| **C#** | `.cs` | **ASP.NET Core** `[Route("...")]` (incl. `[controller]`) + `[HttpGet]`, Minimal API `MapGroup`/`MapGet`/`MapPost` |
| **Ruby** | `.rb` | **Ruby on Rails** `namespace`/`scope` blocks, HTTP verbs, `resources`/`resource` |

## Channel-First Versioning: `/api/{channel}/v{N}/*`

When a system serves separate client boundaries (e.g., a stateful Web BFF and a stateless Mobile DMZ Gateway), put the **channel before the version**:

| Pattern | Status | Reason |
| :--- | :---: | :--- |
| `/api/web/v1/*`, `/api/mobile/v1/*` | Recommended | Independent versioning per client; clean proxy routing (`handle /api/mobile/* -> gateway`) |
| `/api/v1/web/*`, `/api/v1/mobile/*` | Anti-pattern | Couples web and mobile versions together; forces regex/per-version proxy rules |
| `/api/v1/*` | Ambiguous | Unclear ownership once a second client boundary is introduced |

## Rules

| Rule | Severity | Description |
| :--- | :---: | :--- |
| `REST-001` | `error` | Channel-first versioning (`/api/{channel}/v{N}/...`) when `--channel-first` is set |
| `REST-002` | `warning` | Missing API version segment (`v{N}`) |
| `REST-003` | `error` | CRUD verb in path (`getUsers`, `delete-item`, `create_order`); pragmatic `POST` actions allowed |
| `REST-004` | `warning` | Non-`kebab-case` static segment |
| `REST-005` | `warning` | Trailing slash or double slash (`//`) |
| `REST-006` | `warning` | File extension in API path (`.json`, `.xml`, `.php`, `.html`, etc.) |
| `REST-007` | `warning` | Excessive nesting (`> --max-depth` resource segments or `> 2` path params) |
| `REST-008` | `error` | Unsafe `GET` used for mutating action |
| `REST-009` | `error` | Duplicate route `(method, normalized_path)` |
| `REST-010` | `info` | Static route shadowed by an earlier parameterized sibling in the same file |

## Installation

### Run directly (zero install)

```bash
python3 scripts/rest_route_audit.py <target> --api-only --channel-first
```

### Editable CLI install

```bash
pip install -e .
rest-route-audit <target> --api-only --channel-first --inventory --format markdown
```

### Install as an Agent Skill

Symlink or copy this directory into your agent's skills directory (for example `~/.gemini/config/skills/rest-route-audit`).

## Usage Examples

```bash
# Audit Laravel API routes and generate a migration table to /api/web/v1/*
rest-route-audit routes/ \
  --api-only \
  --channel-first \
  --channels web,mobile \
  --default-channel web \
  --inventory \
  --format markdown

# Universal mode via stdin (Laravel route:list --json, or any custom route dumper)
php artisan route:list --json | rest-route-audit --stdin --api-only --channel-first --inventory

# OpenAPI / Swagger spec
rest-route-audit openapi.yaml --api-only --channel-first --format markdown

# Scan only uncommitted git changes
rest-route-audit . --api-only --channel-first --diff

# CI gate (exit 1 on errors or warnings)
rest-route-audit . --api-only --channel-first --strict --format json
```

## Optional Config (`.rest-route-audit.json`)

```json
{
  "api_only": true,
  "channel_first": true,
  "channels": ["web", "mobile", "public", "internal"],
  "default_channel": "web",
  "max_depth": 5,
  "allowed_post_actions": ["expand", "reconcile"],
  "ignore_paths": ["/api/health"],
  "ignore_rules": ["REST-010"]
}
```

## License

MIT — Copyright (c) 2026 Bowo Rahayu
