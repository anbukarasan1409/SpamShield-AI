# ADR-0003: Release models explicitly

**Status:** Accepted
**Date:** 2026-12-28
**Deciders:** Project maintainers

## Context

Today the application trains a model whenever the model file is missing, including during a prediction request. It downloads data without a checksum and silently falls back to 70 example messages if the download fails. Each training run overwrites the previous model, and any Streamlit user can replace it.

As a result, two installations of the same version can give different answers, and nobody can tell which model produced a stored result.

## Decision

Training and serving become separate, and a model is something that is released.

- **Training** is a command that a person or a scheduled job runs. It checks the dataset against a recorded checksum and fails if they differ. It never substitutes other data.
- **A release** is an immutable directory with the artifact and a manifest: version, checksum, dataset fingerprint, split method, library versions and evaluation results.
- **Serving** loads one configured version, and only if the checksum matches. It never trains or downloads anything.
- **Without a model**, the service starts, reports the model as unavailable, and still returns heuristic evidence. The result states that no model was used.
- **Every stored result** records the model version.

A demo model can be built with one documented command. It is marked as a demo in every result.

The legacy application keeps its current behaviour, except that a failed download is logged.

## Options considered

| | A. Explicit local releases | B. MLflow registry from the start | C. Keep training on startup |
|---|---|---|---|
| Complexity | Low | Medium: another service to run | None |
| Reproducible results | Yes | Yes | No |
| Works offline | Yes | Yes, with setup | Only with the demo model |
| First-run convenience | One extra command | Several steps | Best |

**A** gives the important guarantees with files and a manifest.

**B** adds experiment tracking, which is useful once there are several models to compare. It can be added in Phase 4 for training without changing how models are served.

**C** is convenient, but it is the cause of the problems above.

## Consequences

- A new installation needs one more step before model-based results appear. The setup guide and Compose file must make it obvious.
- Results can be traced and reproduced.
- A checksum shows that a file is the one that was released. It does not make an untrusted joblib file safe, so releases must come from a trusted source. A safer format is worth evaluating in Phase 4.

## Action items

1. [x] Load models without automatic training in the new backend (Phase 1).
2. [ ] Define the manifest and the release command (Phase 4).
3. [ ] Decide how official models are distributed, after confirming the dataset licence (Phase 4).
