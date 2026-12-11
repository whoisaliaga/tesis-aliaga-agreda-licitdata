"""Generate docs/07-api/reference.md from the FastAPI OpenAPI contract.

Usage:
    python3 scripts/generar_referencia_api.py            # rewrite the reference
    python3 scripts/generar_referencia_api.py --check    # fail if it is out of date

The contract is read from backend/openapi.json (regenerate it with `make contract`).
The reference lists every endpoint with its access level, parameters, request body
and responses, so it never drifts from the code.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "backend" / "openapi.json"
OUTPUT = ROOT / "docs" / "07-api" / "reference.md"
METHODS = ("get", "post", "put", "patch", "delete")

GROUP_TITLES = {
    "auth": "Authentication",
    "usuarios": "Users and profile",
    "admin": "Administration",
    "catalogos": "Catalogs",
    "licitaciones": "Opportunities, documents and bidders",
    "notificaciones": "Notifications",
    "analisis": "Present analysis",
    "sincronizacion": "Synchronization",
    "health": "Health",
}


def type_of(schema: dict) -> str:
    """Return a compact, readable type for a JSON schema fragment."""
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in schema:
        parts = [type_of(s) for s in schema["anyOf"] if s.get("type") != "null"]
        return " or ".join(parts) or "any"
    kind = schema.get("type", "any")
    if kind == "array":
        return f"array of {type_of(schema.get('items', {}))}"
    if "enum" in schema:
        return "enum(" + ", ".join(map(str, schema["enum"])) + ")"
    if schema.get("format"):
        return f"{kind} ({schema['format']})"
    return str(kind)


def access_of(path: str, operation: dict) -> str:
    """Access level of an operation.

    A documented `403` is what tells the reader that the route needs more than a
    session: the backend publishes that rejection in the contract, so the level
    is derived from the contract instead of from a hand-written list that drifts.
    """
    if not operation.get("security"):
        return "Public"
    if path.startswith("/api/v1/admin"):
        return "Admin"
    if "403" in operation.get("responses", {}):
        return "Session + rol de análisis"
    return "Session"


def group_of(path: str) -> str:
    parts = path.strip("/").split("/")
    key = parts[2] if parts[0] == "api" and len(parts) > 2 else parts[0]
    return key


def cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def render(spec: dict) -> str:
    groups: dict[str, list[tuple[str, str, dict]]] = {}
    for path, item in spec["paths"].items():
        for method in METHODS:
            if method in item:
                groups.setdefault(group_of(path), []).append((path, method, item[method]))

    total = sum(len(v) for v in groups.values())
    lines = [
        "# API Reference",
        "",
        "> Generated from `backend/openapi.json` by `scripts/generar_referencia_api.py`. "
        "Do not edit by hand; run `make api-reference` after `make contract`.",
        "",
        f"API `{spec['info']['title']}` version `{spec['info']['version']}`: "
        f"{total} operations. Conventions (authentication, errors, pagination, dates) are "
        "described in the [API guide](README.md).",
        "",
        "Access levels: **Public** needs no token, **Session** needs a valid bearer token "
        "(every account is an analyst), **Admin** needs the `admin` or `superadmin` role, "
        "and **Session + rol de análisis** needs the analysis role: those routes publish "
        "the `403` that rejects a lower role.",
        "",
    ]
    order = [k for k in GROUP_TITLES if k in groups] + sorted(set(groups) - set(GROUP_TITLES))
    for key in order:
        lines += [f"## {GROUP_TITLES.get(key, key.capitalize())}", ""]
        lines += ["| Method | Path | Access | Summary |", "|---|---|---|---|"]
        for path, method, op in sorted(groups[key], key=lambda t: (t[0], METHODS.index(t[1]))):
            lines.append(
                f"| {method.upper()} | `{path}` | {access_of(path, op)} | "
                f"{cell(op.get('summary', ''))} |"
            )
        lines.append("")
        for path, method, op in sorted(groups[key], key=lambda t: (t[0], METHODS.index(t[1]))):
            lines += [f"### {method.upper()} `{path}`", ""]
            if op.get("description"):
                lines += [op["description"].strip(), ""]
            params = op.get("parameters", [])
            if params:
                lines += ["| Parameter | In | Type | Required | Notes |", "|---|---|---|---|---|"]
                for p in params:
                    schema = p.get("schema", {})
                    notes = []
                    for k in ("default", "minimum", "maximum", "maxLength", "minLength"):
                        if k in schema:
                            notes.append(f"{k}={schema[k]}")
                    lines.append(
                        f"| `{p['name']}` | {p['in']} | {cell(type_of(schema))} | "
                        f"{'yes' if p.get('required') else 'no'} | {', '.join(notes)} |"
                    )
                lines.append("")
            body = op.get("requestBody")
            if body:
                content = body.get("content", {})
                for media, detail in content.items():
                    lines += [
                        f"Request body: `{media}` as `{cell(type_of(detail.get('schema', {})))}`"
                        f"{' (required)' if body.get('required') else ''}.",
                        "",
                    ]
            lines += ["| Status | Meaning | Body |", "|---|---|---|"]
            for status, resp in op.get("responses", {}).items():
                media = next(iter(resp.get("content", {}).values()), {})
                lines.append(
                    f"| {status} | {cell(resp.get('description', ''))} | "
                    f"{cell(type_of(media.get('schema', {}))) if media else '-'} |"
                )
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    if not SPEC.exists():
        print(f"{SPEC} not found; run `make contract` first", file=sys.stderr)
        return 2
    content = render(json.loads(SPEC.read_text(encoding="utf-8")))
    if "--check" in sys.argv:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != content:
            print("docs/07-api/reference.md is out of date; run `make api-reference`")
            return 1
        print("docs/07-api/reference.md is up to date")
        return 0
    OUTPUT.write_text(content, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
