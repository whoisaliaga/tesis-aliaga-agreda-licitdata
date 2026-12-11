# Development

This section is the engineering handbook for LicitData. It explains how to prepare a
workstation, how the repository is organised, which conventions the code follows, how the
backend and frontend share one API contract, how tests are written and run, and how a
change travels from a branch to the main line.

The section describes the development process as it is enforced by the repository itself:
the `Makefile`, the Git hooks in `.githooks/`, the tool configuration in
`backend/pyproject.toml`, `frontend/package.json`, `frontend/eslint.config.js`,
`frontend/vitest.config.ts` and `frontend/playwright.config.ts`, and the helper scripts in
`scripts/`. When a statement here and a configuration file disagree, the configuration file
is the source of truth.

## Contents

| Page | What it covers |
| --- | --- |
| [Environment setup](environment-setup.md) | Requirements, the Docker development stack and its profiles, running the backend and frontend outside Docker, the first administrator, QA data and troubleshooting |
| [Repository layout](repository-layout.md) | Top-level directories, the backend package `licitdata`, the four-layer module structure, the frontend feature folders and the support scripts |
| [Coding standards](coding-standards.md) | Python and TypeScript rules, module boundaries, error handling, SQL, naming and documentation conventions, with the rationale for each |
| [API contract](api-contract.md) | OpenAPI as the single source of truth, type generation for the frontend, naming and envelope rules, and drift detection |
| [Testing guide](testing-guide.md) | How to write and run unit, integration, frontend and end-to-end tests; markers, fixtures, fakes and the QA data set |
| [Development workflow](workflow.md) | Branches, Conventional Commits, Git hooks, local verification before a commit or a pull request, and dependency management |
| [Command reference](command-reference.md) | Every `make` target and the scripts it calls, grouped by purpose |

## Development principles

The development process rests on a small number of principles that recur across the pages
of this section:

1. **Local, reproducible verification.** The project has no hosted continuous-integration
   service. Every check (linters, type checkers, unit and integration suites, end-to-end
   tests, dependency audits, bundle budgets, documentation build) runs from the workstation
   through a `make` target. A green result therefore means the same thing on every machine
   that has Docker, `uv` and Node.js.
2. **One contract between backend and frontend.** FastAPI generates the OpenAPI document and
   the frontend consumes TypeScript types generated from it. No API type is written by
   hand on either side.
3. **Business rules in Python.** Rules live in the `domain` and `application` layers of each
   backend module. The database stores data and enforces integrity; it holds no stored
   procedures and no business triggers.
4. **Tests are part of the change.** A behaviour change carries the test that proves it, and
   a bug fix carries the regression test that would have caught it.
5. **Fail closed on secrets.** Hooks block committing `.env`, `.pem` and `.key` files and run
   a secret scanner on the working tree; the application refuses to start in production
   while a secret keeps its development default.

## Related sections

- [Architecture](../03-architecture/index.md) explains the modular monolith that this
  handbook assumes.
- [Implementation](../05-implementation/index.md) describes each backend module and the
  frontend application in depth.
- [Quality assurance](../08-quality/index.md) defines the test strategy, the quality gates
  and the test catalogue that the commands in this section execute.
- [Operations](../10-operations/index.md) covers installation on a server, configuration
  reference, deployment and backups.
