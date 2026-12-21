<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.png">
    <img src="assets/banner-light.png" alt="rest-route-audit" width="100%" />
  </picture>
</p>

<div align="center">

# Pragmatic RESTful Route Linter for CLI & AI Agents

<code>npx skills add ributwiboworahayu/rest-route-audit</code>

[Demo](#demo) · [Why](#why-rest-route-audit) · [Install](#install) · [Benchmarks](#benchmarks) · [CLI reference](#cli-reference) · [FAQ](#faq)

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-2ea44f?style=flat-square)](scripts/rest_route_audit.py)
[![10+ Frameworks + OpenAPI](https://img.shields.io/badge/stacks-10%2B%20%2B%20OpenAPI-7952b3?style=flat-square)](#supported-frameworks--formats)
[![skills.sh](https://img.shields.io/badge/skills.sh-compatible-0f172a?style=flat-square)](#install)
[![MIT License](https://img.shields.io/badge/license-MIT-f4c430?style=flat-square)](LICENSE)

</div>

---

**rest-route-audit** is a pragmatic RESTful API route linter and **channel-first versioning** auditor written in Python 3 with no external dependencies. It scans real route files across 10+ web ecosystems (plus OpenAPI/Swagger specs and generic JSON via `--stdin`), flags inconsistent prefixes, CRUD verbs, casing, unsafe `GET`s, duplicates, and shadowing, filters to changed files with `--diff`, and audits hundreds of route files in milliseconds.

## Demo

<p align="center">
  <img src="assets/demo.png" alt="rest-route-audit auditing API routes and running the 400-file multi-framework benchmark" width="100%" />
</p>

## Why `rest-route-audit`?

Generic REST cheat sheets are easy to ignore. `rest-route-audit` enforces **deterministic, pragmatic rules** across your codebase and CI before inconsistent routes harden into breaking contracts.

### Channel-first versioning (`/api/{channel}/v{N}/*`)

When a system serves separate client boundaries (e.g., a stateful Web BFF and a stateless Mobile DMZ Gateway), put the **channel before the version**:

| Pattern | Status | Why |
| :--- | :---: | :--- |
| **`/api/web/v1/*`**, **`/api/mobile/v1/*`** | Recommended | Independent release cycles per client; clean proxy routing (`handle /api/mobile/* -> gateway` covers `v1`, `v2`, ...) |
| `/api/v1/web/*`, `/api/v1/mobile/*` | Anti-pattern | Couples web and mobile versions together; forces regex or per-version proxy rules |
| `/api/v1/*` | Ambiguous | Unclear ownership once a second client boundary is introduced |

### Rule catalog

| Rule | Severity | What it catches |
| :--- | :---: | :--- |
| **`REST-001`** | `error` | Channel-first violation (`/api/v1/web/*`, `/api/v1/*`) when `--channel-first` is set |
| **`REST-002`** | `warning` | Missing API version segment (`v{N}`) on `/api/*` |
| **`REST-003`** | `error` | CRUD verb in path (`getUsers`, `delete-item`, `create_order`); pragmatic `POST` actions allowed |
| **`REST-004`** | `warning` | Non-`kebab-case` static segment (`camelCase`, `snake_case`, uppercase) |
| **`REST-005`** | `warning` | Trailing slash or double slash (`//`) |
| **`REST-006`** | `warning` | File extension in API path (`.json`, `.xml`, `.php`, `.html`, etc.) |
| **`REST-007`** | `warning` | Excessive nesting (`> --max-depth` resource segments or `> 2` path params) |
| **`REST-008`** | `error` | Unsafe `GET` used for mutating action (`delete`, `create`, `update`, `expand`, `sync`, etc.) |
| **`REST-009`** | `error` | Duplicate route `(method, normalized_path)` across all scanned targets |
| **`REST-010`** | `info` | Static route shadowed by an earlier parameterized sibling in the same file |

<details>
<summary>Examples of route issues caught</summary>

- **`REST-001` (swapped version/channel):** `GET /api/v1/mobile/visits` → suggests `/api/mobile/v1/visits`.
- **`REST-001` (missing channel):** `GET /api/v1/accounting/accounts/options` → suggests `/api/web/v1/accounting/accounts/options`.
- **`REST-003` + `REST-004` (verb + casing):** `GET /api/web/v1/getUsers` flagged, while `GET /api/web/v1/settings/status` is **not** flagged (`set` requires a word boundary).
- **`REST-008` vs pragmatic `POST`:** `GET /api/web/v1/sales/customers/maps/expand` is flagged as unsafe, while `POST /api/web/v1/sales/customers/maps/expand` passes cleanly.
- **`REST-009` (cross-target duplicate):** `GET /api/web/v1/orders` defined in both `svc-a/routes.php` and `svc-b/routes.go` is caught in one multi-target scan.
- **`REST-010` (shadowing):** `GET /api/web/v1/items/{id}` registered before `GET /api/web/v1/items/options` in the same file.

</details>

## Supported frameworks & formats

Supports **OpenAPI/Swagger**, **universal JSON (`--stdin`)**, and **10+ frameworks**, skipping `vendor/`, `node_modules/`, `target/`, `storage/`, `dist/`, and `build/`:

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

## Install

Use `rest-route-audit` as an **AI coding agent skill** (`SKILL.md` + `scripts/`) or as a **standalone CLI**.

### AI coding agents (`skills.sh`, recommended)

```bash
npx skills add ributwiboworahayu/rest-route-audit
```

Select your agent(s) when prompted, then restart your session.

<details>
<summary>Manual install per agent (Antigravity, Claude Code, Codex, Cursor)</summary>

Clone once:
```bash
git clone --depth 1 https://github.com/ributwiboworahayu/rest-route-audit.git /tmp/rest-route-audit
```

**Antigravity / Gemini CLI (global):**
```bash
mkdir -p ~/.gemini/config/skills/rest-route-audit
cp /tmp/rest-route-audit/SKILL.md ~/.gemini/config/skills/rest-route-audit/
cp -r /tmp/rest-route-audit/scripts ~/.gemini/config/skills/rest-route-audit/
```

**Claude Code (global or project `.claude/skills/rest-route-audit`):**
```bash
mkdir -p ~/.claude/skills/rest-route-audit
cp /tmp/rest-route-audit/SKILL.md ~/.claude/skills/rest-route-audit/
cp -r /tmp/rest-route-audit/scripts ~/.claude/skills/rest-route-audit/
```

**Codex / Cursor / `.agents` (project-local):**
```bash
mkdir -p .agents/skills/rest-route-audit
cp /tmp/rest-route-audit/SKILL.md .agents/skills/rest-route-audit/
cp -r /tmp/rest-route-audit/scripts .agents/skills/rest-route-audit/
```

Remove `/tmp/rest-route-audit` and restart your agent session.

</details>

### Standalone CLI (`pipx`, `uvx`, or direct Python)

```bash
# Install globally with pipx
pipx install git+https://github.com/ributwiboworahayu/rest-route-audit.git

# Run once via uvx without installing
uvx --from git+https://github.com/ributwiboworahayu/rest-route-audit.git \
  rest-route-audit routes/ --api-only --channel-first --inventory

# Run the script directly with Python 3
python3 scripts/rest_route_audit.py routes/ --api-only --channel-first
```

### In agent chat

- "Audit `routes/` with `rest-route-audit` (`--api-only --channel-first`) and show the migration table to `/api/web/v1/*`."
- "Check my uncommitted git changes with `rest-route-audit --diff` before I commit."
- "Pipe `php artisan route:list --json` into `rest-route-audit --stdin --channel-first` and flag any verb or casing issues."

## Benchmarks

Run the built-in synthetic benchmark on your own machine. It generates 400 files across Laravel, Go, Rust (Axum), NestJS, and OpenAPI YAML in a temp directory with seeded clean and non-compliant routes:

```bash
python3 scripts/benchmark.py
# Or increase file count:
python3 scripts/benchmark.py --files 1000
```

Measured on Linux (`Python 3.10.12`, 8 CPUs):
- Laravel subset (`80` files, `160` routes): **0.05s** (`32` errors, `8` warnings)
- OpenAPI YAML subset (`80` files, `240` routes): **0.05s** (`24` errors, `8` warnings)
- Full multi-framework corpus (`400` files, `880` routes): **0.08s** (`104` errors, `22` warnings)

## CLI reference

```bash
# Audit BOTH Web/SSR pages and API routes (Web-Aware mode)
rest-route-audit routes/ --channel-first --channels web,mobile

# Multi-target scan across services + OpenAPI spec
rest-route-audit services/web/routes services/mobile/routes openapi.yaml \
  --api-only --channel-first --channels web,mobile --inventory --format markdown

# Pre-commit check (only changed git files)
rest-route-audit routes/ --api-only --channel-first --diff

# Compare current branch against main
rest-route-audit routes/ --api-only --channel-first --diff main

# Universal stdin mode (works with any framework that dumps routes as JSON)
php artisan route:list --json | rest-route-audit --stdin --api-only --channel-first --inventory

# Strict CI gate (exit 1 on warnings as well as errors)
rest-route-audit . --api-only --channel-first --strict --format json
```

| Flag | Default | Description |
| :--- | :--- | :--- |
| `targets...` | `[]` | One or more files or directories to scan (omit when using `--stdin`) |
| `--stdin` | `false` | Read generic JSON (e.g., `php artisan route:list --json`) or OpenAPI from stdin |
| `--api-only` | `false` | Only inspect `/api/*` routes (skip web / Livewire pages) |
| `--channel-first` | `false` | Enforce `/api/{channel}/v{N}/...` versioning order (`REST-001`) |
| `--channels` | `web,mobile,public,internal` | Comma-separated allowed channel names |
| `--default-channel` | `web` | Default channel used in fix suggestions |
| `--framework` | `auto` | Force parser (`laravel`, `go`, `rust`, `js`, `nestjs`, `nextjs`, `python`, `django`, `spring`, `aspnet`, `rails`, `openapi`, `json`) |
| `--max-depth` | `5` | Maximum resource segments after API version prefix |
| `--diff [REF]` | `None` | Scan only changed git files (worktree + staged + untracked, plus `REF...HEAD` if given) |
| `--inventory` | `false` | Include full route inventory and suggested target paths |
| `--format` | `text` | Output format: `text`, `json`, or `markdown` |
| `--strict` | `false` | Exit `1` on warnings as well as errors |
| `--config` | `None` | Path to optional JSON config file (e.g., `.rest-route-audit.json`) |

<details>
<summary>Optional config file (<code>.rest-route-audit.json</code>)</summary>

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

</details>

## FAQ

**Does `rest-route-audit` require Node.js, PyYAML, or Tree-sitter?**  
No. The auditor is a single Python 3 stdlib script ([scripts/rest_route_audit.py](scripts/rest_route_audit.py)) with zero external dependencies.

**Will scanning a repo root falsely parse `package.json`, `composer.json`, or `docker-compose.yml`?**  
No. In `auto` mode, `.json`, `.yaml`, and `.yml` files are only parsed when they declare top-level `openapi:` / `swagger:` and `paths:`.

**Why are `POST /maps/expand` and `GET /notifications/unread-count` allowed?**  
Because `rest-route-audit` is pragmatic, not dogmatic. Explicit non-CRUD `POST` actions (configurable via `allowed_post_actions`) and read-only noun helper sub-resources are treated as valid patterns.

**Can I audit Web/SSR routes (not just `/api/*`)?**  
Yes. Omit `--api-only` to enable Web-Aware auditing: standard form pages (`GET .../create`, `GET .../new`, `GET .../{id}/edit`) and browser root assets (`/favicon.ico`, `/robots.txt`, `/sitemap.xml`, `/manifest.json`) are allowed on non-`/api/*` paths, while casing issues, unsafe verbs (`GET /customers/delete/{id}`), duplicates, and shadowing (`/{id}` before `/create`) are still flagged.

**How do I run the test suite?**  
```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
