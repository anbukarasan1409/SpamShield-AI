# ADR-0001: Evolve into a modular monolith

**Status:** Accepted
**Date:** 2026-12-28
**Deciders:** Project maintainers

## Context

SpamShield AI is a working Streamlit and FastAPI application of about 4,000 lines on SQLite. The goal is a multi-user platform with investigations, threat intelligence, email forensics and background processing.

The detection code is worth keeping. The storage, interface and process model are not suited to the goal. The project is maintained by a small team, must be easy to self-host, and must stay usable throughout the change.

## Decision

Build one FastAPI codebase divided into modules with clear interfaces. Run the API and the background worker as separate processes from that codebase. Keep inference behind an interface so that it can become its own process later. Move functionality across in phases, and retire a legacy part only when its replacement is tested.

## Options considered

| | A. Modular monolith, phased | B. Rewrite from scratch | C. Microservices |
|---|---|---|---|
| Complexity | Medium | Medium | High |
| Self-hosting effort | Low | Low | High |
| Risk to working features | Low | High | Medium |
| Independent scaling | Worker and inference only | Worker and inference only | Every service |
| Fit for a small team | Good | Fair | Poor |

**A** keeps something working at every step. It needs discipline to keep module boundaries intact.

**B** gives the cleanest start, but discards tested behaviour and leaves nothing usable until late.

**C** isolates failures best, but adds network calls, distributed transactions and deployment work before there is any load to justify them.

## Trade-offs

The two workloads that behave differently from ordinary requests are background jobs and model inference. Option A separates those two and avoids the cost of separating the rest.

## Consequences

- Local setup stays small: web, API, worker, PostgreSQL and Redis.
- Two applications exist side by side for several phases, with some duplicated effort.
- Module boundaries need automated checks, or they will erode.
- Revisit if one module needs its own release schedule or scaling.

## Action items

1. [x] Create the backend package and module layout (Phase 1).
2. [x] Add an import rule that stops modules reaching into each other's internals (Phase 1).
3. [ ] Put inference behind an interface (Phase 4).
