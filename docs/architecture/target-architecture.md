# Target architecture

The platform the [roadmap](../roadmap/README.md) builds towards. After Phase 1, the web application, API, worker, PostgreSQL and Redis run together with the `core` and `system` modules and a thin `detection` module. Everything else on this page is still planned. The reasoning behind the main choices is in the [decision records](../decisions/README.md).

## Shape

One backend codebase, divided into modules, running as separate processes where the workload calls for it.

```text
                     ┌──────────────────────┐
   Browser ─────────►│  Web (Next.js)       │
                     └──────────┬───────────┘
                                │ /api/v1
                     ┌──────────▼───────────┐        ┌──────────────┐
   API clients ─────►│  API (FastAPI)       │───────►│ PostgreSQL   │
                     └──────┬────────┬──────┘        └──────▲───────┘
                            │        │                      │
                     queue  │        │ in-process at first  │
                     ┌──────▼─────┐  │                      │
                     │  Redis     │  │                      │
                     └──────┬─────┘  │                      │
                     ┌──────▼──────┐ │                      │
                     │  Worker     │─┼──────────────────────┘
                     └──┬───────┬──┘ │
        outbound policy │       │    │
                ┌───────▼───┐ ┌─▼────▼────────┐      ┌────────────────┐
                │ Optional  │ │ Inference     │◄─────│ Object storage │
                │ providers │ │ (versioned    │      │ (models, files)│
                └───────────┘ │  artifacts)   │      └────────────────┘
                              └───────────────┘
```

## Modules

Each module owns its tables and exposes a service interface. A module calls another module's service, never its tables.

| Module | Responsibility | Built from | Phase |
|---|---|---|---|
| `core` | Settings, logging, errors, request IDs, database session, rate limiting | New | 1 |
| `system` | Health, readiness and worker monitoring | New | 1 |
| `detection` | Text and URL analysis, evidence, result contract | `ml_engine/`, rule lists in `config.py` | 1 (thin), 4 (full) |
| `identity` | Guests, users, sessions, organisations, roles | New | 3 |
| `intelligence` | Provider interface, caching, health, normalised verdicts | New | 5 |
| `forensics` | Email parsing, header evidence, attachment metadata | New | 5 |
| `investigations` | Investigations, entities, relationships, notes | New | 6 |
| `jobs` | Bulk scans, progress, history | `modules/bulk_analysis.py` as reference | 7 |
| `analytics` | Metrics, exports, notifications | `database/db_manager.py` queries as reference | 7 |

## Detection result

The result keeps four things apart, so that no number can be mistaken for another.

| Field | Meaning | Example source |
|---|---|---|
| `model` | Probability from a named, versioned model, with a `calibrated` flag | TF-IDF classifier |
| `heuristics` | Rule score and the rules that fired | URL and keyword rules |
| `intelligence` | What each external provider reported, or that it was not consulted, failed or had no record | Optional providers |
| `risk` | Final score and level, with the version of the policy that combined the inputs | Fusion policy |

Every evidence item has a kind (`observed`, `model`, `external` or `analyst`), a source and a timestamp.

Two rules apply everywhere:

- **Unknown stays unknown.** A provider with no record, a timeout or a missing credential never lowers the risk and never produces a "safe" verdict.
- **Text and markup never mix.** The API returns character offsets for highlights. The frontend renders them as text. This removes the class of problem behind S1.

## Ownership and tenancy

Every record that belongs to someone carries a `workspace_id`. A workspace is owned by a guest session, a user or an organisation.

- Guest records and account records use the same tables and the same access checks.
- Moving guest work into an account changes ownership of selected records, after the user confirms which ones. It never happens silently.
- Expiry of guest data becomes deletion of one workspace.

Access checks belong in the service layer, with PostgreSQL row-level security as a second barrier to evaluate in Phase 3. The final design gets its own decision record then.

## Security boundaries

| Boundary | Rule |
|---|---|
| Submitted URLs | Parsed as text only. The platform does not fetch them. |
| Outbound requests | Only to configured provider hosts, from one client that blocks private, loopback, link-local, reserved and metadata addresses, and checks the resolved address at connection time |
| Uploaded files | Size and type checks, generated names, stored outside served directories, parsed in the worker with time and memory limits, never executed |
| Model files | Loaded only when the checksum matches the release manifest |
| Message content | Not logged. Stored only as long as the retention setting allows |
| Errors | Clients get a code, a message and a request ID. Details go to the logs |

## Optional parts

The core platform must run with no paid service and no API key. External providers, email delivery and object storage all have a local default: disabled, console output and local disk.

## Deliberately left out for now

- Kubernetes and separate microservices.
- A graph database. PostgreSQL holds entities and relationships, and NetworkX covers analysis until measurements show otherwise.
- Prometheus, Grafana, MLflow and OpenTelemetry in the default setup. They are added as optional services when there is something to observe.
