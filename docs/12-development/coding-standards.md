# Coding standards

These standards keep a small team productive on a codebase that combines data ingestion,
document processing, AI integration and a rich web interface. Most of them are enforced
by tools; the remaining ones are review conventions. Each rule is listed with the reason it
exists.

## Language of the code

Domain identifiers in the code are in Spanish (`licitaciones`, `oferentes`, `analisis`,
`vigilancia`), because the business domain, the SECOP II data source and the users are
Spanish-speaking, and a one-to-one vocabulary between users, data and code avoids
translation errors. The documentation is in English. Infrastructure terms keep their usual
English names (`repository`, `router`, `service`).

## Python

| Rule | Enforcement | Rationale |
| --- | --- | --- |
| Python 3.12 or newer, type hints everywhere | `requires-python`, `mypy` | Type hints document intent and let `mypy` catch contract errors between layers |
| Lint with `ruff`, rule sets `E`, `F`, `I`, `W`, `UP`, `B`, `S`, `C90` | `backend/pyproject.toml`, `make lint`, pre-commit hook | Style, imports, modern syntax, likely bugs, Bandit-derived security rules and cyclomatic complexity in one fast tool |
| Maximum cyclomatic complexity 15 | `[tool.ruff.lint.mccabe]` | Functions stay readable and testable |
| Line length 100 (`E501` not enforced) | `[tool.ruff]` | Long SQL and message strings are tolerated when splitting them would hurt readability |
| A security finding is fixed, or justified with a `# noqa` comment that explains why | Review | Suppressions are visible and reasoned, never silent |
| `mypy` passes on `src` | `make lint` | Non-strict mode with `check_untyped_defs`, `no_implicit_optional` and `warn_redundant_casts` |
| Queries that always return a row wrap `fetchone()` in `licitdata.shared.db.requerida` | Review, `mypy` | Narrows `T | None` to `T` and fails loudly with a clear error instead of an opaque `TypeError` later |

Two `ruff` rules are relaxed on purpose, and the reasons are written next to the
configuration:

- `S608` (string-built SQL) is ignored globally. Every user-provided value travels as a
  `%s` parameter and the concatenated fragments are literals of the repository. The
  SQL-injection regression is pinned by `backend/tests/test_identidad_sqli_regresion.py`
  and by the search tests in `test_licitaciones_integration.py`.
- `B008` (function call in a default argument) is ignored in `src/**/api/*.py`, because
  `Depends()` in the signature is the FastAPI idiom. Tests may use `assert` and fixed test
  credentials (`S101`, `S105`, `S106`, `S107`).

### Placement of logic

- Business rules live in `domain` and `application`. Routers translate HTTP to a use-case
  call and back; they contain no business decisions.
- Repositories use explicit SQL with psycopg 3 and parameterise every value. There is no
  ORM: the read model and the search queries (PostgreSQL full-text ranking with
  `ts_rank_cd` and trigram `similarity` over unaccented names) are expressed directly in SQL, where their cost can be measured with
  `EXPLAIN`.
- The database holds no stored procedures and no business triggers. Rules in Python are
  unit-testable with fakes and stay in one place.
- Functions are small and named after the business action they perform.

## TypeScript

| Rule | Enforcement | Rationale |
| --- | --- | --- |
| Strict TypeScript; `tsc --noEmit` passes | `npm run typecheck`, `make lint`, `npm run build` | The build refuses to produce a bundle with type errors |
| ESLint flat config passes without errors | `npm run lint` | `@eslint/js` and `typescript-eslint` recommended rules, React Hooks rules and `react-refresh/only-export-components` |
| Unused variables are errors unless prefixed with `_` | `frontend/eslint.config.js` | Keeps dead code out while allowing intentional placeholders |
| React Compiler rules `react-hooks/set-state-in-effect` and `react-hooks/purity` are warnings | `frontend/eslint.config.js` | The affected components need rewrites with behaviour risk; warnings keep them visible without blocking work |
| Code is organised by feature under `src/features` | Review | A feature's page, API calls and tests change together |
| Server state lives in TanStack Query; it is not copied into local state | Review | One cache, one invalidation strategy, no stale duplicates |
| API types come from the generated `src/shared/api/schema.d.ts` | Review, [API contract](api-contract.md) | The compiler detects backend changes that break the frontend |
| Components are presentational unless they own a feature workflow | Review | Reusable UI in `src/shared/ui`, workflows in features |

## Module boundaries

- A module exposes application services or ports to other modules; it does not expose its
  repositories.
- A module never imports another module's `infrastructure` package.
- `shared` contains only cross-cutting infrastructure, never business rules.
- A new module follows the four-layer structure described in
  [Repository layout](repository-layout.md).

These boundaries keep the monolith divisible: a module could be extracted into a separate
service without rewriting its neighbours, and a change inside one module has a predictable
blast radius.

## Errors

- Application errors are subclasses of `AppError` (`backend/src/licitdata/shared/errors.py`),
  each with an HTTP status and a stable machine-readable `code`.
- Every error response uses one envelope:
  `{"error": {"code": "not_found", "message": "...", "details": null}}`, with a
  `correlationId` when one is available. Successful responses return the resource directly.
- Responses never contain stack traces, secrets or raw user input. Technical details go to
  the structured JSON log with the correlation identifier, so a user-visible error can be
  traced to its log line.

## Security-sensitive code

- Secrets are read from the environment through `Settings`; they are never hard-coded and
  never logged.
- Stored AI keys are encrypted with `SECRETS_KEY` (`shared/secrets.py`) and the API never
  returns them.
- CSV exports go through `shared/csv_seguro.py`, which neutralises spreadsheet formula
  prefixes.
- Outbound document downloads go through the safe-download path of the `documentos`
  module (HTTPS only, allow-listed hosts, bounded redirects and size).

The security design is documented in [Security and governance](../09-security-and-governance/index.md).

## Commits, branches and pull requests

Conventional Commits, one coherent change per pull request, and tests plus documentation
in the same change. Never commit `.env`, credentials or real user documents. The full
process is in [Development workflow](workflow.md).

## Documentation

- English, present tense, no emojis. `scripts/check_docs.py` rejects emojis and absolute
  local paths in Markdown files.
- Update the relevant page in the same pull request as the code.
- Refer to source paths instead of copying code; copied code goes stale.
- `make docs` builds the site with MkDocs in strict mode, so a broken internal link fails
  the build.
