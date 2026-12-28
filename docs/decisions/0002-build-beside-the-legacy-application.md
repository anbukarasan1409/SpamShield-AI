# ADR-0002: Build beside the legacy application

**Status:** Accepted
**Date:** 2026-12-28
**Deciders:** Project maintainers

## Context

The existing application uses top-level Python packages with generic names: `api`, `config`, `database`, `modules` and `utils`. A new backend with any of the same names would clash with them. The Streamlit interface must remain available until the new frontend covers the same functions.

## Decision

Leave the legacy files where they are. Put new code in two new directories:

```text
SpamShield-AI/
├── web/                    Next.js frontend
├── backend/
│   ├── pyproject.toml      Runtime and development dependencies, locked
│   ├── src/spamshield/     core, detection, identity, intelligence, ...
│   ├── migrations/         Alembic
│   └── tests/
├── docs/
├── compose.yaml
└── app.py, api/, config.py, database/, ml_engine/, modules/, utils/   (legacy)
```

The new backend reaches the existing detection code through one adapter module. The adapter loads the model with automatic training turned off and never writes to SQLite. It is the only place in `backend/` allowed to import legacy packages, and it is deleted when Phase 4 moves the detection code across.

Legacy code receives bug and security fixes only.

## Options considered

| | A. New directories, legacy untouched | B. Move legacy into `legacy/` first | C. Convert in place |
|---|---|---|---|
| Effort now | Low | Medium | High |
| Risk to working features | Low | Medium: every import and documented command changes | High |
| Repository tidiness | Fair until parity | Good | Good at the end |
| Clear history | Yes | Large move commit | Mixed |

**A** is slightly untidy but cannot break what works.

**B** looks better from the first day, but changes every import path and documented command for code that will be removed.

**C** avoids duplication, but the application would be partly broken for several phases.

## Consequences

- `streamlit run app.py` and `uvicorn api.main:app` keep working unchanged.
- The repository root stays crowded until the legacy application is removed.
- SQLite history is not migrated automatically. It has no owner information, so importing it into a multi-user database needs an explicit choice by whoever runs the instance.

## Action items

1. [x] Create `backend/` and `web/` (Phase 1).
2. [x] Write the adapter and tests that pin its behaviour (Phase 1).
3. [ ] Agree a parity checklist and removal date for the legacy application (Phase 7).
