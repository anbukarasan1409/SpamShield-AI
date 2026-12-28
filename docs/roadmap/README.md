# Roadmap

The plan from the current application to the platform. One phase is completed at a time, and each needs approval before the next begins. IDs such as S1 refer to the [audit findings](../architecture/audit-findings.md).

| Phase | Outcome | Status |
|---|---|---|
| 0. Audit and foundation | Current state, target and plan are documented | Done |
| 1. Platform foundation | New frontend, API, database, queue and CI run together | In review |
| 2. Design system and frontend | Complete black-and-white interface and landing page | Not started |
| 3. Identity and guest mode | Guests, accounts, organisations and tenant isolation | Not started |
| 4. Detection and ML platform | Structured results from versioned models | Not started |
| 5. Intelligence and email forensics | Optional providers and `.eml` analysis | Not started |
| 6. Investigations and graph | Persistent investigations with an interactive graph | Not started |
| 7. Analytics, bulk and feed | Background scans, metrics, exports | Not started |
| 8. Security and production readiness | Audited, load-tested and documented | Not started |
| 9. Open-source release | A new developer can run and contribute | Not started |

Deployment and domains are discussed after Phase 9. Nothing is deployed before then without approval.

## Adjustments recommended by the audit

These change the order of some work, not the scope. They were approved with Phase 0 and are included in Phase 1.

1. **Fix five defects in the current code at the start of Phase 1:** S1, D1, D2, D3 and D4. The new backend will call the same code, so it would inherit them.
2. **Add a thin `/api/v1/detections` endpoint in Phase 1.** The landing page in Phase 2 is built around a working analysis, but detection is not integrated until Phase 4. An adapter over the existing engine closes that gap without placeholder results. Phase 4 then replaces what is behind the endpoint.
3. **Add basic rate and size limits in Phase 1,** together with that endpoint, instead of waiting for guest sessions in Phase 3.

## Phase details

### Phase 1: Platform foundation

- Fix S1 and D1 to D4, each with a regression test that fails first.
- Make the existing tests independent of local state (T1), and pin legacy dependencies (T3, T9, M5).
- Create `backend/`: settings, structured logging, request IDs, error format, health and readiness endpoints, SQLAlchemy, Alembic, Redis and a worker with one real task.
- Create `web/`: Next.js and TypeScript, with a page that shows live API status.
- Add the detection adapter and endpoint, with limits (S6, S7, S10).
- Add Docker Compose, and CI for lint, types, tests, migrations and image builds.

**Check:** all services start, migrations apply and roll back, CI passes, and the legacy application still passes its tests.

### Phase 2: Design system and frontend

- Tokens, typography, components, navigation, and loading, empty and error states.
- Landing page and analysis view on the Phase 1 endpoint.
- Shells for the remaining pages. Pages without a backend say so plainly.

**Check:** consistent at mobile and desktop widths, usable by keyboard, automated accessibility checks pass.

**Needs:** the reference images (see below).

### Phase 3: Identity and guest mode

- Guest sessions, registration, login, verification, recovery and session management.
- Workspaces, organisations and roles, with isolation tests for every endpoint (S2).
- Retention, export and deletion (S3).
- Moving guest work to an account, with confirmation.

**Check:** a user can never read or change another workspace's records, shown by tests.

### Phase 4: Detection and ML platform

- Move detection code into the backend and remove the adapter (T4, T5).
- Rebuild URL parsing and brand rules (D5 to D7), and make the channel meaningful or say that it is not (D8).
- Remove duplicates before splitting (M1), and add PR-AUC, calibration and error rates (M2).
- Model releases with manifests and checksums (M4, S4).
- Compare further models, such as character n-grams, a URL classifier and DistilBERT, against the current baseline. Replace it only if results support that.

**Check:** the new pipeline matches or beats the recorded baseline on the deduplicated split.

### Phase 5: Intelligence and email forensics

- Provider interface with timeouts, retries, caching, circuit breaking and health.
- DNS and RDAP first, because they need no account. Then reputation providers.
- `.eml` and header parsing, authentication evidence and attachment hashes.
- Outbound request policy with tests for private addresses, redirects and DNS rebinding.

**Check:** analysis completes with every provider disabled or failing.

**Needs:** a review of each provider's current terms, quotas and commercial limits before it is built. A provider without test credentials is documented as untested.

### Phase 6: Investigations and graph

- Investigations, entities, relationships, notes and history, with provenance on every relationship.
- Cytoscape.js graph with search, filters, multi-selection and expansion.

**Check:** the graph shows only stored data, and permissions hold for every action.

### Phase 7: Analytics, bulk and feed

- Background bulk scans with progress, history and safe exports (S9).
- Dashboards and notifications from stored data.
- Parity checklist for the legacy application, and a decision on removing it.

**Check:** progress and totals match the database.

### Phase 8: Security and production readiness

- Audits of authentication, isolation, outbound requests and uploads.
- Load tests, indexing, monitoring, and a backup and restore exercise.

**Check:** no known critical issue remains, and a restore has been carried out.

### Phase 9: Open-source release

- Contribution, security and conduct documents, templates, screenshots and release notes.

**Check:** someone new to the project can run it from the documentation alone.

## Open items

| Item | Needed by |
|---|---|
| The four reference images (Flowsint, ARGUS, architecture, Claude) were not available during Phase 0. The target architecture is based on the written brief. | Phase 2 |
| The licence of the UCI dataset needs confirming at its source before any trained model is distributed. | Phase 4 |
| Repository settings such as branch protection and security alerts need the repository owner. | Phase 1 |
| Contacts for security reports and conduct issues. | Phase 9 |
