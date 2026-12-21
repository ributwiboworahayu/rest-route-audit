#!/usr/bin/env python3
"""Zero-dependency pragmatic RESTful route & channel-first versioning auditor."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

DEFAULT_CHANNELS: Tuple[str, ...] = ("web", "mobile", "public", "internal")
DEFAULT_CHANNEL = "web"
DEFAULT_MAX_DEPTH = 5

CRUD_VERBS: Tuple[str, ...] = (
    "get",
    "list",
    "fetch",
    "create",
    "add",
    "new",
    "update",
    "edit",
    "modify",
    "delete",
    "remove",
    "destroy",
    "save",
    "store",
    "show",
    "index",
    "read",
    "set",
)

MUTATING_ACTIONS: Set[str] = {
    "delete",
    "remove",
    "destroy",
    "create",
    "add",
    "update",
    "edit",
    "modify",
    "save",
    "store",
    "expand",
    "revoke",
    "sync",
    "upload",
    "uploads",
    "import",
    "logout",
    "cancel",
    "approve",
    "reject",
    "publish",
    "archive",
    "restore",
    "send",
    "retry",
}

DEFAULT_ALLOWED_POST_ACTIONS: Set[str] = {
    "expand",
    "search",
    "export",
    "import",
    "verify",
    "refresh",
    "revoke",
    "sync",
    "login",
    "logout",
    "upload",
    "uploads",
}

FILE_EXTENSIONS_BAD: Tuple[str, ...] = (".json", ".xml", ".php", ".html", ".htm", ".csv", ".yaml", ".yml")

WEB_FORM_GET_ACTIONS: Set[str] = {"create", "new", "edit"}
WEB_STATIC_ROOT_PATHS: Set[str] = {
    "/favicon.ico",
    "/robots.txt",
    "/sitemap.xml",
    "/manifest.json",
    "/site.webmanifest",
    "/browserconfig.xml",
}

KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VERSION_RE = re.compile(r"^v\d+$")
PARAM_SEG_RE = re.compile(r"^(?:\{[^}]+\}|:[A-Za-z_][A-Za-z0-9_]*|<[^>]+>|\*)$")
VERB_PREFIX_RE = re.compile(
    r"^(" + "|".join(re.escape(v) for v in CRUD_VERBS) + r")(?:[A-Z]|[-_])"
)

EXCLUDED_DIRS: Set[str] = {
    ".git",
    "vendor",
    "node_modules",
    "storage",
    "target",
    "dist",
    "build",
    "__pycache__",
    ".venv",
    "venv",
    ".pytest_cache",
}

TEST_DIRS: Set[str] = {"tests", "test", "__tests__", "spec", "specs", "fixtures", "mocks"}
TEST_FILE_RE = re.compile(
    r"(?:Test\.php|_test\.go|\.(?:test|spec)\.[cm]?[jt]s$|^test_.*\.py$|_test\.py$|Test\.(?:java|kt)$|Tests?\.cs$|_spec\.rb$)"
)
GRPC_CONNECT_PATH_RE = re.compile(
    r"^/[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+\.[A-Z][A-Za-z0-9_]*/[A-Z][A-Za-z0-9_]*$"
)
RUST_TEST_ATTR_RE = re.compile(r"#\[\s*(?:cfg\s*\(\s*test\s*\)|test|tokio::test|actix_rt::test)\b")

FRAMEWORK_EXTS: Dict[str, Set[str]] = {
    "laravel": {".php"},
    "go": {".go"},
    "rust": {".rs"},
    "js": {".js", ".ts", ".mjs", ".cjs", ".mts"},
    "python": {".py"},
    "spring": {".java", ".kt"},
    "aspnet": {".cs"},
    "rails": {".rb"},
    "openapi": {".yaml", ".yml"},
    "json": {".json"},
}

EXT_TO_FRAMEWORK: Dict[str, str] = {
    ext: fw for fw, exts in FRAMEWORK_EXTS.items() for ext in exts
}

OPENAPI_METHODS: Set[str] = {"get", "post", "put", "patch", "delete", "options", "head"}

LARAVEL_ROUTE_RE = re.compile(
    r"\bRoute::(get|post|put|patch|delete|options|any|match|apiResource|resource|livewire)\s*\(",
    re.IGNORECASE,
)
LARAVEL_MATCH_RE = re.compile(
    r"\bRoute::match\s*\(\s*\[([^\]]+)\]\s*,\s*(['\"])([^'\"]+)\2",
    re.IGNORECASE,
)
LARAVEL_FIRST_PATH_RE = re.compile(
    r"\bRoute::(get|post|put|patch|delete|options|any|apiResource|resource|livewire)\s*\(\s*(['\"])([^'\"]+)\2",
    re.IGNORECASE,
)
LARAVEL_PREFIX_RE = re.compile(
    r"\bRoute::prefix\s*\(\s*(['\"])([^'\"]+)\1\s*\)",
    re.IGNORECASE,
)
LARAVEL_GROUP_PREFIX_RE = re.compile(
    r"\bRoute::group\s*\(\s*\[[^\]]*['\"]prefix['\"]\s*=>\s*(['\"])([^'\"]+)\1",
    re.IGNORECASE,
)
LARAVEL_NAME_RE = re.compile(r"->\s*name\s*\(\s*(['\"])([^'\"]+)\1\s*\)")

GO_METHOD_RE = re.compile(
    r"\.\s*(Get|Post|Put|Patch|Delete|Options|Any|GET|POST|PUT|PATCH|DELETE|OPTIONS|ANY)\s*\(\s*\"([^\"]+)\""
)
GO_HANDLEFUNC_RE = re.compile(
    r"\bhttp\.HandleFunc\s*\(\s*\"(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)\s+([^\"]+)\""
)
GO_ROUTE_PREFIX_RE = re.compile(r"\.\s*(?:Route|Group)\s*\(\s*\"([^\"]+)\"")

RUST_AXUM_ROUTE_RE = re.compile(r"\.\s*route\s*\(\s*\"([^\"]+)\"\s*,\s*")
RUST_AXUM_METHOD_RE = re.compile(
    r"(?:\b|::)(get|post|put|patch|delete|options|head|any)\s*\("
)
RUST_ACTIX_ATTR_RE = re.compile(
    r"#\[\s*(get|post|put|patch|delete|head|options)\s*\(\s*\"([^\"]+)\""
)

JS_ROUTE_RE = re.compile(
    r"(?:^|[\s;,(])(?:[A-Za-z_$][A-Za-z0-9_$]*)\.(get|post|put|patch|delete|options|all)\s*\(\s*(['\"`])(/[^'\"`]*)\2"
)

PY_DECORATOR_RE = re.compile(
    r"^\s*@[A-Za-z_][A-Za-z0-9_.]*\.(get|post|put|patch|delete|options)\s*\(\s*(['\"])([^'\"]+)\2"
)
PY_FLASK_ROUTE_RE = re.compile(
    r"^\s*@[A-Za-z_][A-Za-z0-9_.]*\.route\s*\(\s*(['\"])([^'\"]+)\1(?:[^)]*methods\s*=\s*\[([^\]]+)\])?"
)
DJANGO_PATH_RE = re.compile(r"\b(re_path|path)\s*\(\s*r?(['\"])([^'\"]*)\2")

NEST_CONTROLLER_RE = re.compile(
    r"@Controller\s*\(\s*(?:\{\s*path\s*:\s*)?(?:['\"`]([^'\"`]*)['\"`])?"
)
NEST_METHOD_RE = re.compile(
    r"@(Get|Post|Put|Patch|Delete|Options|All)\s*\(\s*(?:['\"`]([^'\"`]*)['\"`])?\s*\)"
)

NEXT_EXPORT_FN_RE = re.compile(
    r"\bexport\s+(?:async\s+)?function\s+(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)\b"
)
NEXT_EXPORT_CONST_RE = re.compile(
    r"\bexport\s+const\s+(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)\s*="
)
NEXT_ROUTE_FILE_RE = re.compile(r"^route\.(?:ts|js|mts|mjs)$", re.IGNORECASE)

SPRING_MAPPING_RE = re.compile(
    r"@(Get|Post|Put|Patch|Delete|Request)Mapping\b(?:\s*\(([^)]*)\))?"
)
SPRING_STR_ARG_RE = re.compile(
    r"(?:(?:value|path)\s*=\s*)?\"([^\"]*)\""
)
SPRING_REQ_METHOD_RE = re.compile(
    r"RequestMethod\.(GET|POST|PUT|PATCH|DELETE|OPTIONS|HEAD)"
)
SPRING_CLASS_RE = re.compile(r"\b(?:class|interface)\s+\w+")

ASPNET_ROUTE_ATTR_RE = re.compile(r"\[Route\s*\(\s*\"([^\"]+)\"\s*\)\]")
ASPNET_CLASS_RE = re.compile(r"\bclass\s+(\w+)")
ASPNET_HTTP_ATTR_RE = re.compile(
    r"\[(Http(?:Get|Post|Put|Patch|Delete|Options))(?:\s*\(\s*\"([^\"]*)\"\s*\))?\]"
)
ASPNET_MAP_GROUP_RE = re.compile(
    r"\b(?:var|[A-Za-z_][A-Za-z0-9_<>]*)\s+(\w+)\s*=\s*(\w+)\.MapGroup\s*\(\s*\"([^\"]+)\""
)
ASPNET_MAP_METHOD_RE = re.compile(
    r"\b(\w+)\.(Map(?:Get|Post|Put|Patch|Delete))\s*\(\s*\"([^\"]+)\""
)

RAILS_NAMESPACE_RE = re.compile(r"^\s*namespace\s+:(\w+)\b")
RAILS_SCOPE_RE = re.compile(r"^\s*scope\s+(?:path:\s*)?(['\"])([^'\"]+)\1")
RAILS_VERB_RE = re.compile(r"^\s*(get|post|put|patch|delete|options)\s+(['\"])([^'\"]+)\2")
RAILS_RESOURCES_RE = re.compile(r"^\s*(resources?)\s+:(\w+)\b")

YAML_KEY_VAL_RE = re.compile(r"^(\s*)(['\"]?)([^'\":#]+?)\2\s*:(.*)$")


@dataclass
class RouteEntry:
    file: str
    line: int
    method: str
    path: str
    framework: str
    route_name: Optional[str] = None
    is_page: bool = False
    suggested_path: Optional[str] = None


@dataclass
class Finding:
    rule_id: str
    severity: str  # "error" | "warning" | "info"
    file: str
    line: int
    method: str
    path: str
    message: str
    suggestion: Optional[str] = None


@dataclass
class AuditConfig:
    api_only: bool = False
    prod_only: bool = False
    channel_first: bool = False
    channels: Tuple[str, ...] = DEFAULT_CHANNELS
    default_channel: str = DEFAULT_CHANNEL
    framework: str = "auto"
    max_depth: int = DEFAULT_MAX_DEPTH
    allowed_post_actions: Set[str] = field(default_factory=lambda: set(DEFAULT_ALLOWED_POST_ACTIONS))
    ignore_paths: Tuple[str, ...] = ()
    ignore_rules: Set[str] = field(default_factory=set)


def join_prefix_and_path(prefix: str, path: str) -> str:
    """Join a route group prefix and a route path while preserving literal anomalies."""
    if not prefix:
        return path if path.startswith("/") else "/" + path
    clean_prefix = "/" + prefix.strip("/")
    if not path or path == "/":
        return clean_prefix
    if path.startswith("/"):
        return clean_prefix + path
    return clean_prefix + "/" + path


def strip_php_strings_and_comments(line: str, in_block_comment: bool) -> Tuple[str, bool]:
    """Return a line with PHP comments and string literals blanked out for safe brace counting."""
    out: List[str] = []
    i = 0
    n = len(line)
    in_quote: Optional[str] = None
    while i < n:
        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_quote:
            if ch == "\\":
                i += 2
                continue
            if ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "/":
            break
        if ch == "#":
            break
        if ch in ("'", '"'):
            in_quote = ch
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block_comment


def find_laravel_route_name(lines: Sequence[str], start_idx: int) -> Optional[str]:
    """Look ahead from a Route:: opening line to find a chained ->name('...') call."""
    # Fast path: single-line definition
    m = LARAVEL_NAME_RE.search(lines[start_idx])
    if m and (");" in lines[start_idx] or "->name(" in lines[start_idx]):
        return m.group(2)

    paren_depth = 0
    in_block = False
    started = False
    # Locate the Route:: call's opening parenthesis
    call_match = LARAVEL_ROUTE_RE.search(lines[start_idx])
    if not call_match:
        return None
    scan_col = call_match.end() - 1

    for idx in range(start_idx, len(lines)):
        segment = lines[idx][scan_col:] if idx == start_idx else lines[idx]
        cleaned, in_block = strip_php_strings_and_comments(segment, in_block)
        # If paren_depth returned to 0 on a previous line, check this line for ->name()
        if started and paren_depth == 0:
            nm = LARAVEL_NAME_RE.search(lines[idx])
            if nm:
                return nm.group(2)
            if ";" in cleaned:
                break
            continue

        for pos, ch in enumerate(cleaned):
            if ch == "(":
                paren_depth += 1
                started = True
            elif ch == ")":
                paren_depth -= 1
                if started and paren_depth == 0:
                    # Check remainder of this line (from raw line best-effort)
                    nm = LARAVEL_NAME_RE.search(lines[idx])
                    if nm:
                        return nm.group(2)
                    if ";" in cleaned[pos:]:
                        return None
                    break
        if started and paren_depth <= 0 and ";" in cleaned:
            break
    return None


def extract_laravel_routes(file_path: str, content: str) -> List[RouteEntry]:
    lines = content.splitlines()
    entries: List[RouteEntry] = []
    brace_depth = 0
    in_block = False
    # Stack of (brace_depth_when_opened, prefix)
    prefix_stack: List[Tuple[int, str]] = []
    pending_prefix: Optional[str] = None
    pending_prefix_lines = 0

    for idx, raw_line in enumerate(lines):
        line_no = idx + 1
        stripped = raw_line.strip()

        # Track prefix declarations before brace counting
        if not in_block and not stripped.startswith(("//", "*", "#")):
            pm = LARAVEL_PREFIX_RE.search(raw_line) or LARAVEL_GROUP_PREFIX_RE.search(raw_line)
            if pm:
                pending_prefix = pm.group(2)
                pending_prefix_lines = 4

        cleaned, in_block = strip_php_strings_and_comments(raw_line, in_block)

        # Extract routes on non-comment code
        if stripped and not stripped.startswith(("//", "*", "/*", "#")):
            active_prefix = ""
            for _, p in prefix_stack:
                active_prefix = join_prefix_and_path(active_prefix, p) if active_prefix else p

            mm = LARAVEL_MATCH_RE.search(raw_line)
            if mm:
                methods_raw = mm.group(1)
                raw_path = mm.group(3)
                full_path = join_prefix_and_path(active_prefix, raw_path)
                rname = find_laravel_route_name(lines, idx)
                for m_item in re.findall(r"['\"]([A-Za-z]+)['\"]", methods_raw):
                    entries.append(
                        RouteEntry(
                            file=file_path,
                            line=line_no,
                            method=m_item.upper(),
                            path=full_path,
                            framework="laravel",
                            route_name=rname,
                        )
                    )
            else:
                fm = LARAVEL_FIRST_PATH_RE.search(raw_line)
                if fm:
                    raw_method = fm.group(1).lower()
                    raw_path = fm.group(3)
                    full_path = join_prefix_and_path(active_prefix, raw_path)
                    rname = find_laravel_route_name(lines, idx)
                    if raw_method == "livewire":
                        entries.append(
                            RouteEntry(
                                file=file_path,
                                line=line_no,
                                method="GET",
                                path=full_path,
                                framework="laravel",
                                route_name=rname,
                                is_page=True,
                            )
                        )
                    elif raw_method in ("apiresource", "resource"):
                        entries.append(
                            RouteEntry(
                                file=file_path,
                                line=line_no,
                                method="RESOURCE",
                                path=full_path,
                                framework="laravel",
                                route_name=rname,
                            )
                        )
                    else:
                        entries.append(
                            RouteEntry(
                                file=file_path,
                                line=line_no,
                                method=raw_method.upper(),
                                path=full_path,
                                framework="laravel",
                                route_name=rname,
                            )
                        )

        # Update brace depth & prefix stack
        opens = cleaned.count("{")
        closes = cleaned.count("}")
        if opens > 0 and pending_prefix is not None:
            # Bind prefix to the first opening brace (group closure)
            prefix_stack.append((brace_depth + 1, pending_prefix))
            pending_prefix = None
            pending_prefix_lines = 0
        elif pending_prefix is not None:
            pending_prefix_lines -= 1
            if pending_prefix_lines <= 0:
                pending_prefix = None

        brace_depth += opens
        for _ in range(closes):
            while prefix_stack and prefix_stack[-1][0] >= brace_depth:
                prefix_stack.pop()
            brace_depth = max(0, brace_depth - 1)

    return entries


def extract_go_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    lines = content.splitlines()
    brace_depth = 0
    prefix_stack: List[Tuple[int, str]] = []
    pending_prefix: Optional[str] = None

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if stripped.startswith("//"):
            continue
        line_no = idx + 1

        pm = GO_ROUTE_PREFIX_RE.search(raw_line)
        if pm:
            pending_prefix = pm.group(1)

        active_prefix = ""
        for _, p in prefix_stack:
            active_prefix = join_prefix_and_path(active_prefix, p) if active_prefix else p

        hf = GO_HANDLEFUNC_RE.search(raw_line)
        if hf:
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=line_no,
                    method=hf.group(1).upper(),
                    path=join_prefix_and_path(active_prefix, hf.group(2)),
                    framework="go",
                )
            )
        else:
            for mm in GO_METHOD_RE.finditer(raw_line):
                path = mm.group(2)
                if not path.startswith("/") and path != "":
                    continue
                entries.append(
                    RouteEntry(
                        file=file_path,
                        line=line_no,
                        method=mm.group(1).upper(),
                        path=join_prefix_and_path(active_prefix, path),
                        framework="go",
                    )
                )

        # Simple brace tracking ignoring string literals
        cleaned = re.sub(r"\"(?:\\.|[^\"\\])*\"", "", raw_line.split("//")[0])
        opens = cleaned.count("{")
        closes = cleaned.count("}")
        if opens > 0 and pending_prefix is not None:
            prefix_stack.append((brace_depth + 1, pending_prefix))
            pending_prefix = None
        brace_depth += opens
        for _ in range(closes):
            while prefix_stack and prefix_stack[-1][0] >= brace_depth:
                prefix_stack.pop()
            brace_depth = max(0, brace_depth - 1)

    return entries


def _strip_rust_strings_and_comments(line: str, in_block_comment: bool) -> Tuple[str, bool]:
    out: List[str] = []
    i = 0
    n = len(line)
    in_string = False
    while i < n:
        ch = line[i]
        nxt = line[i + 1] if i + 1 < n else ""
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_string:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "/":
            break
        if ch == '"':
            in_string = True
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out), in_block_comment


def extract_rust_routes(file_path: str, content: str, prod_only: bool = False) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    lines = content.splitlines()
    pending_test_block = False
    skip_brace_depth: Optional[int] = None
    brace_depth = 0
    in_block_comment = False

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        line_no = idx + 1

        if prod_only:
            cleaned, in_block_comment = _strip_rust_strings_and_comments(raw_line, in_block_comment)
            if skip_brace_depth is None and not in_block_comment and RUST_TEST_ATTR_RE.search(stripped):
                pending_test_block = True

            opens = cleaned.count("{")
            closes = cleaned.count("}")

            if skip_brace_depth is None and pending_test_block and opens > 0:
                skip_brace_depth = brace_depth
                pending_test_block = False

            was_skipping = skip_brace_depth is not None
            brace_depth += opens - closes
            if skip_brace_depth is not None and brace_depth <= skip_brace_depth:
                skip_brace_depth = None
            if was_skipping:
                continue
            if pending_test_block and ";" in cleaned and opens == 0:
                pending_test_block = False

        if stripped.startswith("//"):
            continue

        am = RUST_ACTIX_ATTR_RE.search(raw_line)
        if am:
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=line_no,
                    method=am.group(1).upper(),
                    path=am.group(2),
                    framework="rust",
                )
            )
            continue

        rm = RUST_AXUM_ROUTE_RE.search(raw_line)
        if rm:
            path = rm.group(1)
            rest = raw_line[rm.end():]
            methods = [m.group(1).upper() for m in RUST_AXUM_METHOD_RE.finditer(rest)]
            if not methods:
                methods = ["ANY"]
            for method in methods:
                entries.append(
                    RouteEntry(
                        file=file_path,
                        line=line_no,
                        method=method,
                        path=path,
                        framework="rust",
                    )
                )

    return entries


def extract_nestjs_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    controller_prefix = ""
    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith(("//", "*", "/*")):
            continue
        cm = NEST_CONTROLLER_RE.search(raw_line)
        if cm:
            controller_prefix = (cm.group(1) or "").strip()
            continue
        mm = NEST_METHOD_RE.search(raw_line)
        if mm:
            method = mm.group(1).upper()
            if method == "ALL":
                method = "ANY"
            sub = (mm.group(2) or "").strip()
            path = join_prefix_and_path(controller_prefix, sub) if (controller_prefix or sub) else "/"
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=method,
                    path=path,
                    framework="nestjs",
                )
            )
    return entries


def derive_nextjs_route_path(full_path: Path) -> Optional[str]:
    if not NEXT_ROUTE_FILE_RE.match(full_path.name):
        return None
    parts = list(full_path.parent.parts)
    if "app" not in parts:
        return None
    # Use the last 'app' directory segment
    app_idx = len(parts) - 1 - parts[::-1].index("app")
    route_parts: List[str] = []
    for seg in parts[app_idx + 1 :]:
        if re.match(r"^\([^)]+\)$", seg):
            continue  # Route group like (admin)
        m_opt_catch = re.match(r"^\[\[\.\.\.([^\]]+)\]\]$", seg)
        if m_opt_catch:
            route_parts.append("{" + m_opt_catch.group(1) + "}")
            continue
        m_catch = re.match(r"^\[\.\.\.([^\]]+)\]$", seg)
        if m_catch:
            route_parts.append("{" + m_catch.group(1) + "}")
            continue
        m_dyn = re.match(r"^\[([^\]]+)\]$", seg)
        if m_dyn:
            route_parts.append("{" + m_dyn.group(1) + "}")
            continue
        route_parts.append(seg)
    return "/" + "/".join(route_parts) if route_parts else "/"


def extract_nextjs_routes(file_path: str, content: str, full_path: Optional[Path] = None) -> List[RouteEntry]:
    target = full_path if full_path is not None else Path(file_path)
    route_path = derive_nextjs_route_path(target)
    if route_path is None:
        return []
    entries: List[RouteEntry] = []
    seen_methods: Set[str] = set()
    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith(("//", "*", "/*")):
            continue
        for pat in (NEXT_EXPORT_FN_RE, NEXT_EXPORT_CONST_RE):
            m = pat.search(raw_line)
            if m:
                method = m.group(1).upper()
                if method not in seen_methods:
                    seen_methods.add(method)
                    entries.append(
                        RouteEntry(
                            file=file_path,
                            line=idx + 1,
                            method=method,
                            path=route_path,
                            framework="nextjs",
                        )
                    )
    return entries


def extract_js_routes(file_path: str, content: str, full_path: Optional[Path] = None) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith(("//", "*", "/*")):
            continue
        for mm in JS_ROUTE_RE.finditer(raw_line):
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=mm.group(1).upper(),
                    path=mm.group(3),
                    framework="js",
                )
            )
    entries.extend(extract_nestjs_routes(file_path, content))
    entries.extend(extract_nextjs_routes(file_path, content, full_path=full_path))
    return entries


def extract_django_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith("#"):
            continue
        dm = DJANGO_PATH_RE.search(raw_line)
        if not dm:
            continue
        fn_name, raw_path = dm.group(1), dm.group(3)
        if fn_name == "re_path":
            raw_path = raw_path.lstrip("^").rstrip("$")
        norm = "/" + raw_path.lstrip("/") if raw_path else "/"
        entries.append(
            RouteEntry(
                file=file_path,
                line=idx + 1,
                method="ANY",
                path=norm,
                framework="django",
            )
        )
    return entries


def extract_python_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith("#"):
            continue
        dm = PY_DECORATOR_RE.search(raw_line)
        if dm:
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=dm.group(1).upper(),
                    path=dm.group(3),
                    framework="python",
                )
            )
            continue
        fm = PY_FLASK_ROUTE_RE.search(raw_line)
        if fm:
            path = fm.group(2)
            methods_raw = fm.group(3)
            methods = (
                [m.upper() for m in re.findall(r"['\"]([A-Za-z]+)['\"]", methods_raw)]
                if methods_raw
                else ["GET"]
            )
            for method in methods:
                entries.append(
                    RouteEntry(
                        file=file_path,
                        line=idx + 1,
                        method=method,
                        path=path,
                        framework="python",
                    )
                )
    if "urlpatterns" in content:
        entries.extend(extract_django_routes(file_path, content))
    return entries


def extract_spring_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    lines = content.splitlines()
    class_prefix = ""
    pending_class_prefix: Optional[str] = None
    in_class = False

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if stripped.startswith(("//", "*", "/*")):
            continue
        mm = SPRING_MAPPING_RE.search(raw_line)
        if mm:
            kind = mm.group(1).upper()
            args_raw = mm.group(2) or ""
            arg_match = SPRING_STR_ARG_RE.search(args_raw)
            sub_path = arg_match.group(1) if arg_match else ""
            if kind == "REQUEST":
                rm_match = SPRING_REQ_METHOD_RE.search(args_raw)
                if not rm_match and not in_class:
                    pending_class_prefix = sub_path
                    continue
                method = rm_match.group(1).upper() if rm_match else "ANY"
                # If class declaration follows immediately without method=, treat as class prefix
                if not rm_match and idx + 1 < len(lines) and SPRING_CLASS_RE.search(lines[idx + 1]):
                    pending_class_prefix = sub_path
                    continue
            else:
                method = kind
            full_path = join_prefix_and_path(class_prefix, sub_path) if (class_prefix or sub_path) else "/"
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=method,
                    path=full_path,
                    framework="spring",
                )
            )
            continue
        if SPRING_CLASS_RE.search(raw_line):
            in_class = True
            if pending_class_prefix is not None:
                class_prefix = pending_class_prefix
                pending_class_prefix = None
            else:
                class_prefix = ""
    return entries


def _pascal_to_kebab(name: str) -> str:
    return re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", name).lower()


def extract_aspnet_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    controller_route = ""
    pending_route: Optional[str] = None
    group_prefixes: Dict[str, str] = {}

    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if stripped.startswith(("//", "*", "/*")):
            continue

        rm = ASPNET_ROUTE_ATTR_RE.search(raw_line)
        if rm:
            pending_route = rm.group(1)
            continue

        cm = ASPNET_CLASS_RE.search(raw_line)
        if cm:
            cls_name = cm.group(1)
            if pending_route is not None:
                token_name = cls_name[:-10] if cls_name.endswith("Controller") else cls_name
                controller_route = re.sub(
                    r"\[controller\]", _pascal_to_kebab(token_name), pending_route, flags=re.IGNORECASE
                )
                pending_route = None
            continue

        hm = ASPNET_HTTP_ATTR_RE.search(raw_line)
        if hm:
            method = hm.group(1)[4:].upper()
            sub = hm.group(2) or ""
            if sub.startswith("~/"):
                path = sub[1:]
            else:
                path = join_prefix_and_path(controller_route, sub) if (controller_route or sub) else "/"
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=method,
                    path=path,
                    framework="aspnet",
                )
            )
            continue

        gm = ASPNET_MAP_GROUP_RE.search(raw_line)
        if gm:
            var_name, parent_var, prefix = gm.group(1), gm.group(2), gm.group(3)
            parent_prefix = group_prefixes.get(parent_var, "")
            group_prefixes[var_name] = join_prefix_and_path(parent_prefix, prefix) if parent_prefix else prefix
            continue

        mm = ASPNET_MAP_METHOD_RE.search(raw_line)
        if mm:
            var_name, map_fn, sub = mm.group(1), mm.group(2), mm.group(3)
            method = map_fn[3:].upper()
            base = group_prefixes.get(var_name, "")
            path = join_prefix_and_path(base, sub)
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=method,
                    path=path,
                    framework="aspnet",
                )
            )
    return entries


def extract_rails_routes(file_path: str, content: str) -> List[RouteEntry]:
    entries: List[RouteEntry] = []
    block_stack: List[str] = []  # prefix pushed for each open block ("" if non-prefix block)

    def current_prefix() -> str:
        acc = ""
        for p in block_stack:
            if p:
                acc = join_prefix_and_path(acc, p) if acc else p
        return acc

    for idx, raw_line in enumerate(content.splitlines()):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        code_no_comment = raw_line.split("#", 1)[0]
        opens_block = bool(re.search(r"\bdo\s*(?:\|[^|]*\|)?\s*$", code_no_comment))

        nm = RAILS_NAMESPACE_RE.match(raw_line)
        if nm and opens_block:
            block_stack.append(nm.group(1))
            continue

        sm = RAILS_SCOPE_RE.match(raw_line)
        if sm and opens_block:
            block_stack.append(sm.group(2))
            continue

        vm = RAILS_VERB_RE.match(raw_line)
        if vm:
            entries.append(
                RouteEntry(
                    file=file_path,
                    line=idx + 1,
                    method=vm.group(1).upper(),
                    path=join_prefix_and_path(current_prefix(), vm.group(3)),
                    framework="rails",
                )
            )
        else:
            rm = RAILS_RESOURCES_RE.match(raw_line)
            if rm:
                entries.append(
                    RouteEntry(
                        file=file_path,
                        line=idx + 1,
                        method="RESOURCE",
                        path=join_prefix_and_path(current_prefix(), rm.group(2)),
                        framework="rails",
                    )
                )

        if opens_block:
            block_stack.append("")
        elif re.match(r"^\s*end\b", raw_line):
            if block_stack:
                block_stack.pop()
    return entries


def extract_openapi_json(file_path: str, content: str) -> List[RouteEntry]:
    try:
        data = json.loads(content)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    if ("openapi" not in data and "swagger" not in data) or not isinstance(data.get("paths"), dict):
        return []

    lines = content.splitlines()
    entries: List[RouteEntry] = []
    for path_key, ops in data["paths"].items():
        if not isinstance(path_key, str) or not isinstance(ops, dict):
            continue
        needle = f'"{path_key}"'
        line_no = next((i + 1 for i, ln in enumerate(lines) if needle in ln), 1)
        for method_key in ops.keys():
            if isinstance(method_key, str) and method_key.lower() in OPENAPI_METHODS:
                entries.append(
                    RouteEntry(
                        file=file_path,
                        line=line_no,
                        method=method_key.upper(),
                        path=path_key,
                        framework="openapi",
                    )
                )
    return entries


def extract_openapi_yaml(file_path: str, content: str) -> List[RouteEntry]:
    lines = content.splitlines()
    is_openapi = any(re.match(r"^(?:openapi|swagger)\s*:", ln) for ln in lines)
    if not is_openapi:
        return []

    entries: List[RouteEntry] = []
    in_paths = False
    paths_indent = 0
    path_indent: Optional[int] = None
    method_indent: Optional[int] = None
    current_path: Optional[str] = None

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        m = YAML_KEY_VAL_RE.match(raw_line)
        if not m:
            continue
        indent = len(m.group(1))
        key = m.group(3).strip()

        if not in_paths:
            if indent == 0 and key == "paths":
                in_paths = True
                paths_indent = indent
                path_indent = None
                method_indent = None
                current_path = None
            continue

        if indent <= paths_indent:
            break

        if path_indent is None:
            path_indent = indent

        if indent == path_indent:
            if key.startswith("/"):
                current_path = key
                method_indent = None
            else:
                current_path = None
            continue

        if current_path is not None and indent > path_indent:
            if method_indent is None:
                method_indent = indent
            if indent == method_indent and key.lower() in OPENAPI_METHODS:
                entries.append(
                    RouteEntry(
                        file=file_path,
                        line=idx + 1,
                        method=key.upper(),
                        path=current_path,
                        framework="openapi",
                    )
                )
    return entries


def extract_generic_json_routes(file_path: str, content: str) -> List[RouteEntry]:
    try:
        data = json.loads(content)
    except ValueError:
        return []
    if isinstance(data, dict) and isinstance(data.get("routes"), list):
        items = data["routes"]
    elif isinstance(data, list):
        items = data
    else:
        return []

    entries: List[RouteEntry] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        raw_path = item.get("path") or item.get("uri")
        if not isinstance(raw_path, str) or not raw_path.strip():
            continue
        path = raw_path.strip()
        if not path.startswith("/"):
            path = "/" + path
        raw_method = str(item.get("method", "GET")).upper()
        methods = [m.strip() for m in raw_method.split("|") if m.strip()]
        if "GET" in methods and "HEAD" in methods:
            methods = [m for m in methods if m != "HEAD"]
        rname = item.get("name")
        rname_str = str(rname) if isinstance(rname, str) and rname else None
        src_file = str(item.get("file") or file_path)
        try:
            src_line = int(item.get("line") or 0)
        except (TypeError, ValueError):
            src_line = 0
        for method in methods:
            entries.append(
                RouteEntry(
                    file=src_file,
                    line=src_line,
                    method=method,
                    path=path,
                    framework="json",
                    route_name=rname_str,
                )
            )
    return entries


def extract_routes(
    file_path: str,
    content: str,
    framework: str,
    full_path: Optional[Path] = None,
    prod_only: bool = False,
) -> List[RouteEntry]:
    if framework == "laravel":
        return extract_laravel_routes(file_path, content)
    if framework == "go":
        return extract_go_routes(file_path, content)
    if framework == "rust":
        return extract_rust_routes(file_path, content, prod_only=prod_only)
    if framework == "js":
        return extract_js_routes(file_path, content, full_path=full_path)
    if framework == "nestjs":
        return extract_nestjs_routes(file_path, content)
    if framework == "nextjs":
        return extract_nextjs_routes(file_path, content, full_path=full_path)
    if framework == "python":
        return extract_python_routes(file_path, content)
    if framework == "django":
        return extract_django_routes(file_path, content)
    if framework == "spring":
        return extract_spring_routes(file_path, content)
    if framework == "aspnet":
        return extract_aspnet_routes(file_path, content)
    if framework == "rails":
        return extract_rails_routes(file_path, content)
    if framework == "openapi":
        if file_path.lower().endswith(".json"):
            return extract_openapi_json(file_path, content)
        return extract_openapi_yaml(file_path, content)
    if framework == "json":
        return extract_generic_json_routes(file_path, content)
    return []


def is_param_segment(seg: str) -> bool:
    return bool(PARAM_SEG_RE.match(seg))


def normalize_path_for_dedup(path: str) -> str:
    stripped = path.rstrip("/") or "/"
    parts = [("{}" if is_param_segment(p) else p) for p in stripped.split("/")]
    return "/".join(parts)


def split_api_prefix_and_rest(path: str, channels: Sequence[str]) -> Tuple[List[str], List[str]]:
    """Split path segments into (api_prefix_segments, resource_segments)."""
    segs = [s for s in path.split("/") if s != ""]
    if not segs or segs[0] != "api":
        return [], segs

    ch_set = set(channels)
    if len(segs) >= 3 and segs[1] in ch_set and VERSION_RE.match(segs[2]):
        return segs[:3], segs[3:]
    if len(segs) >= 3 and VERSION_RE.match(segs[1]) and segs[2] in ch_set:
        return segs[:3], segs[3:]
    if len(segs) >= 2 and VERSION_RE.match(segs[1]):
        return segs[:2], segs[2:]
    if len(segs) >= 2 and segs[1] in ch_set:
        return segs[:2], segs[2:]
    return segs[:1], segs[1:]


def check_channel_first(
    path: str, channels: Sequence[str], default_channel: str
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Validate /api/{channel}/v{N}/... format.
    Returns (message, suggested_path, kind) or (None, None, None) if valid.
    kind is one of: 'swapped', 'missing_channel', 'missing_version_after_channel', 'missing_both'.
    """
    ch_alt = "|".join(re.escape(c) for c in channels)
    valid_re = re.compile(rf"^/api/(?:{ch_alt})/v\d+(?:/.*)?$")
    if valid_re.match(path):
        return None, None, None

    swapped_re = re.compile(rf"^/api/(v\d+)/({ch_alt})(/.*)?$")
    ms = swapped_re.match(path)
    if ms:
        ver, ch, rest = ms.group(1), ms.group(2), ms.group(3) or ""
        suggested = f"/api/{ch}/{ver}{rest}"
        return (
            f"Version appears before channel ('{ver}/{ch}'). Put channel first for independent versioning and clean gateway routing.",
            suggested,
            "swapped",
        )

    missing_ch_re = re.compile(r"^/api/(v\d+)(/.*)?$")
    mc = missing_ch_re.match(path)
    if mc:
        ver, rest = mc.group(1), mc.group(2) or ""
        suggested = f"/api/{default_channel}/{ver}{rest}"
        return (
            f"Missing channel segment after '/api/'. Expected '/api/{{channel}}/{ver}/...' (allowed: {', '.join(channels)}).",
            suggested,
            "missing_channel",
        )

    ch_no_ver_re = re.compile(rf"^/api/({ch_alt})(/.*)?$")
    mcv = ch_no_ver_re.match(path)
    if mcv:
        ch, rest = mcv.group(1), mcv.group(2) or ""
        suggested = f"/api/{ch}/v1{rest}"
        return None, suggested, "missing_version_after_channel"

    rest = path[4:] if path.startswith("/api") else path
    if rest and not rest.startswith("/"):
        rest = "/" + rest
    suggested = f"/api/{default_channel}/v1{rest}"
    return (
        f"API route must follow '/api/{{channel}}/v{{N}}/...' (allowed channels: {', '.join(channels)}).",
        suggested,
        "missing_both",
    )


def has_crud_verb(seg: str) -> Optional[str]:
    lower = seg.lower()
    if lower in CRUD_VERBS:
        return lower
    m = VERB_PREFIX_RE.match(seg)
    if m:
        return m.group(1).lower()
    return None


def audit_routes(routes: Sequence[RouteEntry], config: AuditConfig) -> List[Finding]:
    findings: List[Finding] = []
    seen_routes: Dict[Tuple[str, str], RouteEntry] = {}
    # Per-file route history for shadowing detection (REST-010)
    file_history: Dict[str, List[Tuple[RouteEntry, List[str]]]] = {}

    def emit(
        rule_id: str,
        severity: str,
        route: RouteEntry,
        message: str,
        suggestion: Optional[str] = None,
    ) -> None:
        if rule_id in config.ignore_rules:
            return
        findings.append(
            Finding(
                rule_id=rule_id,
                severity=severity,
                file=route.file,
                line=route.line,
                method=route.method,
                path=route.path,
                message=message,
                suggestion=suggestion,
            )
        )

    for route in routes:
        path = route.path
        is_api = path == "/api" or path.startswith("/api/")
        segs = [s for s in path.split("/") if s != ""]
        _, resource_segs = split_api_prefix_and_rest(path, config.channels)

        # REST-001: Channel-first versioning
        if is_api and config.channel_first:
            msg, suggested, kind = check_channel_first(path, config.channels, config.default_channel)
            if suggested:
                route.suggested_path = suggested
            if msg:
                emit("REST-001", "error", route, msg, suggested)

        # REST-002: Missing API version
        if is_api:
            has_version = any(VERSION_RE.match(s) for s in segs[1:3])
            if not has_version:
                ch_hint = segs[1] if len(segs) >= 2 and segs[1] in config.channels else config.default_channel
                rest_start = 2 if (len(segs) >= 2 and segs[1] in config.channels) else 1
                rest = "/" + "/".join(segs[rest_start:]) if len(segs) > rest_start else ""
                suggested_v = f"/api/{ch_hint}/v1{rest}"
                if not route.suggested_path:
                    route.suggested_path = suggested_v
                emit(
                    "REST-002",
                    "warning",
                    route,
                    "API path is missing a version segment (e.g., 'v1').",
                    suggested_v,
                )

        # REST-005: Trailing slash or double slash
        if "//" in path or (len(path) > 1 and path.endswith("/")):
            cleaned = re.sub(r"/{2,}", "/", path)
            if len(cleaned) > 1 and cleaned.endswith("/"):
                cleaned = cleaned.rstrip("/")
            emit(
                "REST-005",
                "warning",
                route,
                "Path contains a trailing slash or double slash.",
                cleaned,
            )

        is_web_static_root = (not is_api) and (path.lower() in WEB_STATIC_ROOT_PATHS)

        # REST-006: File extension in path (allow standard browser root files on web routes)
        if segs and not is_web_static_root:
            last_seg = segs[-1]
            lower_last = last_seg.lower()
            for ext in FILE_EXTENSIONS_BAD:
                if lower_last.endswith(ext):
                    suggested_no_ext = path[: -len(ext)]
                    emit(
                        "REST-006",
                        "warning",
                        route,
                        f"Path includes file extension '{ext}'. Use Content-Type / Accept headers instead.",
                        suggested_no_ext,
                    )
                    break

        # Inspect resource segments for REST-003, REST-004, REST-008
        for seg_idx, seg in enumerate(resource_segs):
            if is_param_segment(seg):
                continue

            # Strip known file extension before casing check so REST-006 & REST-004 don't collide
            seg_for_case = seg
            for ext in FILE_EXTENSIONS_BAD:
                if seg_for_case.lower().endswith(ext):
                    seg_for_case = seg_for_case[: -len(ext)]
                    break

            # REST-004: Non-kebab-case segment
            if not is_web_static_root and seg_for_case and not KEBAB_RE.match(seg_for_case):
                kebab = re.sub(r"([a-z0-9])([A-Z])", r"\1-\2", seg_for_case)
                kebab = kebab.replace("_", "-").lower()
                emit(
                    "REST-004",
                    "warning",
                    route,
                    f"Segment '{seg}' is not kebab-case.",
                    f"Use '{kebab}' instead of '{seg}'.",
                )

            lower_seg = seg.lower()
            is_web_form_leaf = (
                (not is_api)
                and route.method == "GET"
                and seg_idx == len(resource_segs) - 1
                and lower_seg in WEB_FORM_GET_ACTIONS
            )

            # REST-008: Unsafe GET on mutating action
            if not is_web_form_leaf and route.method == "GET" and lower_seg in MUTATING_ACTIONS:
                emit(
                    "REST-008",
                    "error",
                    route,
                    f"HTTP GET used for mutating action segment '{seg}'.",
                    "Use POST, PUT, PATCH, or DELETE instead of GET.",
                )

            # REST-003: Verb in path
            if not is_web_form_leaf:
                verb = has_crud_verb(seg)
                if verb:
                    if route.method == "POST" and lower_seg in config.allowed_post_actions:
                        continue
                    emit(
                        "REST-003",
                        "error",
                        route,
                        f"CRUD verb '{verb}' found in path segment '{seg}'. Express actions with HTTP methods instead.",
                        "Replace with a plural noun resource + HTTP method (GET/POST/PUT/PATCH/DELETE).",
                    )

        # REST-007: Excessive nesting
        param_count = sum(1 for s in resource_segs if is_param_segment(s))
        if len(resource_segs) > config.max_depth or param_count > 2:
            emit(
                "REST-007",
                "warning",
                route,
                f"Path nesting is deep ({len(resource_segs)} resource segments, {param_count} path params; limits: {config.max_depth} segments, 2 params).",
                "Consider flattening sub-resources or using query filters.",
            )

        # REST-009: Duplicate route
        norm_key = (route.method, normalize_path_for_dedup(path))
        if norm_key in seen_routes:
            prev = seen_routes[norm_key]
            emit(
                "REST-009",
                "error",
                route,
                f"Duplicate route ({route.method} {normalize_path_for_dedup(path)}) already defined at {prev.file}:{prev.line}.",
                "Remove or consolidate the duplicate route definition.",
            )
        else:
            seen_routes[norm_key] = route

        # REST-010: Route shadowing (same file, same method, same segment count)
        history = file_history.setdefault(route.file, [])
        for prev_route, prev_segs in history:
            if prev_route.method != route.method:
                continue
            if len(prev_segs) != len(segs):
                continue
            if prev_segs == segs:
                continue
            # Check if every differing position is param in prev and static in current
            shadows = False
            conflict = False
            for ps, cs in zip(prev_segs, segs):
                if ps == cs:
                    continue
                if is_param_segment(ps) and not is_param_segment(cs):
                    shadows = True
                else:
                    conflict = True
                    break
            if shadows and not conflict:
                emit(
                    "REST-010",
                    "info",
                    route,
                    f"Route may be shadowed by earlier parameterized route '{prev_route.method} {prev_route.path}' at line {prev_route.line}.",
                    "Register static routes before parameterized sibling routes.",
                )
                break
        history.append((route, segs))

    return findings


def detect_framework(path: Path, forced: str) -> Optional[str]:
    if forced != "auto":
        return forced
    return EXT_TO_FRAMEWORK.get(path.suffix.lower())


def get_git_changed_files(target: Path, diff_ref: Optional[str] = "") -> Optional[Set[Path]]:
    try:
        root_proc = subprocess.run(
            ["git", "-C", str(target if target.is_dir() else target.parent), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
        )
        repo_root = Path(root_proc.stdout.strip())
        changed: Set[Path] = set()

        status_proc = subprocess.run(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            capture_output=True,
            text=True,
            check=True,
        )
        for line in status_proc.stdout.splitlines():
            if len(line) < 4:
                continue
            rel = line[3:].strip()
            if " -> " in rel:
                rel = rel.split(" -> ", 1)[1].strip()
            changed.add((repo_root / rel).resolve())

        if diff_ref:
            diff_proc = subprocess.run(
                ["git", "-C", str(repo_root), "diff", "--name-only", f"{diff_ref}...HEAD"],
                capture_output=True,
                text=True,
                check=True,
            )
            for line in diff_proc.stdout.splitlines():
                rel = line.strip()
                if rel:
                    changed.add((repo_root / rel).resolve())

        return changed
    except (subprocess.SubprocessError, FileNotFoundError):
        return None


def collect_files(
    target: Path, framework: str, diff_ref: Optional[str] = None, prod_only: bool = False
) -> List[Tuple[Path, str]]:
    changed_set = get_git_changed_files(target, diff_ref) if diff_ref is not None else None
    results: List[Tuple[Path, str]] = []

    if target.is_file():
        if changed_set is not None and target.resolve() not in changed_set:
            return results
        if prod_only and TEST_FILE_RE.search(target.name):
            return results
        fw = detect_framework(target, framework)
        if fw:
            results.append((target, fw))
        return results

    excluded = EXCLUDED_DIRS | (TEST_DIRS if prod_only else set())
    for dirpath, dirnames, filenames in os.walk(target):
        dirnames[:] = sorted(d for d in dirnames if d not in excluded)
        for fname in sorted(filenames):
            if prod_only and TEST_FILE_RE.search(fname):
                continue
            fpath = Path(dirpath) / fname
            if changed_set is not None and fpath.resolve() not in changed_set:
                continue
            fw = detect_framework(fpath, framework)
            if fw:
                results.append((fpath, fw))
    return results


def load_config_file(config_path: Optional[str]) -> Dict[str, object]:
    if not config_path:
        return {}
    p = Path(config_path)
    if not p.is_file():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Config file must contain a JSON object.")
    return data


def build_config(args: argparse.Namespace) -> AuditConfig:
    file_cfg = load_config_file(args.config)

    channels_raw = args.channels
    if channels_raw is None and isinstance(file_cfg.get("channels"), list):
        channels = tuple(str(c).strip() for c in file_cfg["channels"] if str(c).strip())
    elif channels_raw is not None:
        channels = tuple(c.strip() for c in channels_raw.split(",") if c.strip())
    else:
        channels = DEFAULT_CHANNELS

    default_channel = args.default_channel or str(file_cfg.get("default_channel", DEFAULT_CHANNEL))
    max_depth = args.max_depth if args.max_depth is not None else int(file_cfg.get("max_depth", DEFAULT_MAX_DEPTH))
    api_only = bool(args.api_only or file_cfg.get("api_only", False))
    prod_only = bool(args.prod_only or file_cfg.get("prod_only", False))
    channel_first = bool(args.channel_first or file_cfg.get("channel_first", False))
    framework = args.framework or str(file_cfg.get("framework", "auto"))

    allowed_post = set(DEFAULT_ALLOWED_POST_ACTIONS)
    if isinstance(file_cfg.get("allowed_post_actions"), list):
        allowed_post.update(str(a).lower() for a in file_cfg["allowed_post_actions"])

    ignore_paths = tuple(str(p) for p in file_cfg.get("ignore_paths", [])) if isinstance(file_cfg.get("ignore_paths"), list) else ()
    ignore_rules = {str(r).upper() for r in file_cfg.get("ignore_rules", [])} if isinstance(file_cfg.get("ignore_rules"), list) else set()

    return AuditConfig(
        api_only=api_only,
        prod_only=prod_only,
        channel_first=channel_first,
        channels=channels,
        default_channel=default_channel,
        framework=framework,
        max_depth=max_depth,
        allowed_post_actions=allowed_post,
        ignore_paths=ignore_paths,
        ignore_rules=ignore_rules,
    )


def format_text(routes: Sequence[RouteEntry], findings: Sequence[Finding], show_inventory: bool) -> str:
    lines: List[str] = []
    counts = {"error": 0, "warning": 0, "info": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    if show_inventory:
        lines.append("=== Route Inventory ===")
        for r in routes:
            target = f" -> {r.suggested_path}" if r.suggested_path else ""
            name_part = f" [{r.route_name}]" if r.route_name else ""
            lines.append(f"  {r.method:<8} {r.path}{target}{name_part} ({r.file}:{r.line})")
        lines.append("")

    if findings:
        lines.append("=== Findings ===")
        for f in findings:
            lines.append(f"[{f.severity.upper()}] {f.rule_id} {f.method} {f.path} ({f.file}:{f.line})")
            lines.append(f"  {f.message}")
            if f.suggestion:
                lines.append(f"  Suggestion: {f.suggestion}")
        lines.append("")
    else:
        lines.append("No REST route issues found.")

    lines.append(
        f"Summary: {len(routes)} routes scanned, {counts['error']} error(s), "
        f"{counts['warning']} warning(s), {counts['info']} info."
    )
    return "\n".join(lines)


def format_markdown(routes: Sequence[RouteEntry], findings: Sequence[Finding], show_inventory: bool) -> str:
    lines: List[str] = []
    counts = {"error": 0, "warning": 0, "info": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1

    lines.append(
        f"**Summary:** {len(routes)} routes scanned — "
        f"**{counts['error']}** error(s), **{counts['warning']}** warning(s), **{counts['info']}** info."
    )
    lines.append("")

    if show_inventory:
        lines.append("## Route Inventory")
        lines.append("")
        lines.append("| Method | Current Path | Target Path | Route Name | Location |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for r in routes:
            target = f"`{r.suggested_path}`" if r.suggested_path else "OK"
            rname = f"`{r.route_name}`" if r.route_name else "-"
            lines.append(f"| `{r.method}` | `{r.path}` | {target} | {rname} | `{r.file}:{r.line}` |")
        lines.append("")

    lines.append("## Findings")
    lines.append("")
    if not findings:
        lines.append("No REST route issues found.")
    else:
        lines.append("| Severity | Rule | Method | Path | Message | Suggestion | Location |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
        for f in findings:
            sugg = f"`{f.suggestion}`" if f.suggestion else "-"
            lines.append(
                f"| **{f.severity.upper()}** | `{f.rule_id}` | `{f.method}` | `{f.path}` | "
                f"{f.message} | {sugg} | `{f.file}:{f.line}` |"
            )
    return "\n".join(lines)


def format_json(routes: Sequence[RouteEntry], findings: Sequence[Finding], show_inventory: bool) -> str:
    counts = {"error": 0, "warning": 0, "info": 0}
    for f in findings:
        counts[f.severity] = counts.get(f.severity, 0) + 1
    payload: Dict[str, object] = {
        "summary": {
            "routes_scanned": len(routes),
            "errors": counts["error"],
            "warnings": counts["warning"],
            "info": counts["info"],
        },
        "findings": [asdict(f) for f in findings],
    }
    if show_inventory:
        payload["routes"] = [asdict(r) for r in routes]
    return json.dumps(payload, indent=2)


def filter_routes(entries: Sequence[RouteEntry], config: AuditConfig) -> List[RouteEntry]:
    filtered: List[RouteEntry] = []
    for entry in entries:
        # Auto-skip gRPC / ConnectRPC procedure paths (/<pkg>.<Service>/<Method>)
        if GRPC_CONNECT_PATH_RE.match(entry.path):
            continue
        if config.ignore_paths and any(entry.path.startswith(p) for p in config.ignore_paths):
            continue
        if config.api_only:
            if entry.is_page or not (entry.path == "/api" or entry.path.startswith("/api/")):
                continue
        filtered.append(entry)
    return filtered


def _collect_routes_for_target(
    target: Path, config: AuditConfig, diff_ref: Optional[str], show_prefix: bool = False
) -> List[RouteEntry]:
    files = collect_files(target, config.framework, diff_ref, prod_only=config.prod_only)
    base_dir = target if target.is_dir() else target.parent
    routes: List[RouteEntry] = []

    for fpath, fw in files:
        try:
            content = fpath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        try:
            rel_path = fpath.relative_to(base_dir)
            rel = f"{target.name}/{rel_path}" if (show_prefix and target.is_dir()) else str(rel_path)
        except ValueError:
            rel = str(fpath)

        # In auto mode, treat .json strictly as OpenAPI (ignore package.json/composer.json/etc.)
        effective_fw = "openapi" if (config.framework == "auto" and fw == "json") else fw
        extracted = extract_routes(
            rel, content, effective_fw, full_path=fpath.resolve(), prod_only=config.prod_only
        )
        routes.extend(filter_routes(extracted, config))
    return routes


def run_audit_many(
    targets: Sequence[Path], config: AuditConfig, diff_ref: Optional[str] = None
) -> Tuple[List[RouteEntry], List[Finding]]:
    all_routes: List[RouteEntry] = []
    seen_files: Set[Path] = set()
    multi = len(targets) > 1
    for target in targets:
        resolved = target.resolve()
        if resolved in seen_files:
            continue
        seen_files.add(resolved)
        all_routes.extend(_collect_routes_for_target(target, config, diff_ref, show_prefix=multi))
    findings = audit_routes(all_routes, config)
    return all_routes, findings


def run_audit(
    target: Path, config: AuditConfig, diff_only: bool = False
) -> Tuple[List[RouteEntry], List[Finding]]:
    return run_audit_many([target], config, diff_ref="" if diff_only else None)


def run_audit_stdin(content: str, config: AuditConfig) -> Tuple[List[RouteEntry], List[Finding]]:
    if config.framework == "openapi":
        extracted = extract_openapi_json("<stdin>", content) or extract_openapi_yaml("<stdin>", content)
    else:
        extracted = extract_generic_json_routes("<stdin>", content)
    routes = filter_routes(extracted, config)
    findings = audit_routes(routes, config)
    return routes, findings


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="rest-route-audit",
        description="Pragmatic RESTful route and channel-first API versioning auditor.",
    )
    parser.add_argument(
        "targets",
        nargs="*",
        default=[],
        help="File(s) or director(ies) to scan (omit with --stdin)",
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read route definitions from stdin as generic JSON (e.g., php artisan route:list --json) or OpenAPI",
    )
    parser.add_argument("--api-only", action="store_true", help="Only inspect /api/* routes (skip web/Livewire pages)")
    parser.add_argument(
        "--prod-only",
        action="store_true",
        help="Exclude test directories, test files, and Rust #[cfg(test)] blocks",
    )
    parser.add_argument(
        "--channel-first",
        action="store_true",
        help="Enforce /api/{channel}/v{N}/... versioning order (REST-001)",
    )
    parser.add_argument(
        "--channels",
        default=None,
        help="Comma-separated allowed channels (default: web,mobile,public,internal)",
    )
    parser.add_argument(
        "--default-channel",
        default=None,
        help="Default channel used in fix suggestions (default: web)",
    )
    parser.add_argument(
        "--framework",
        choices=(
            "auto",
            "laravel",
            "go",
            "rust",
            "js",
            "nestjs",
            "nextjs",
            "python",
            "django",
            "spring",
            "aspnet",
            "rails",
            "openapi",
            "json",
        ),
        default="auto",
        help="Force framework parser or auto-detect by file extension",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=None,
        help=f"Maximum resource segments after API version prefix (default: {DEFAULT_MAX_DEPTH})",
    )
    parser.add_argument(
        "--diff",
        nargs="?",
        const="",
        default=None,
        metavar="REF",
        help="Only scan changed git files (worktree + staged + untracked, optionally plus diff against REF...HEAD)",
    )
    parser.add_argument("--inventory", action="store_true", help="Include full route inventory and target paths")
    parser.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument("--strict", action="store_true", help="Exit 1 on warnings as well as errors")
    parser.add_argument("--config", default=None, help="Path to optional JSON config file (e.g. .rest-route-audit.json)")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    if not args.stdin and not args.targets:
        print("Error: provide at least one target path or pass --stdin.", file=sys.stderr)
        return 2

    try:
        config = build_config(args)
    except (OSError, ValueError) as exc:
        print(f"Error loading config: {exc}", file=sys.stderr)
        return 2

    if args.stdin:
        routes, findings = run_audit_stdin(sys.stdin.read(), config)
    else:
        target_paths = [Path(t) for t in args.targets]
        for tp in target_paths:
            if not tp.exists():
                print(f"Error: target does not exist: {tp}", file=sys.stderr)
                return 2
        routes, findings = run_audit_many(target_paths, config, diff_ref=args.diff)

    if args.format == "json":
        print(format_json(routes, findings, args.inventory))
    elif args.format == "markdown":
        print(format_markdown(routes, findings, args.inventory))
    else:
        print(format_text(routes, findings, args.inventory))

    has_error = any(f.severity == "error" for f in findings)
    has_warning = any(f.severity == "warning" for f in findings)
    if has_error or (args.strict and has_warning):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
