# Audit findings

Findings from the Phase 0 audit of commit `192346d`. The tables describe the code as it was then. [Status](#status) says what has been fixed since. The Phase column says when each item is planned; see the [roadmap](../roadmap/README.md).

**Basis** says how a finding was established: *reproduced* means it was observed by running the code, *read* means it comes from reading the source only.

## Status

Updated at the end of Phase 1.

| Finding | Status |
|---|---|
| S1, D1, D2, D3, D4 | Fixed, with regression tests |
| S7 | Fixed |
| M3 | Fixed. A failed download is logged. |
| T1, T3, T6 | Fixed |
| M5, T9 | Contained by pinned versions. The deprecated calls remain in legacy code. |
| S5 | Fixed for the new backend, which never downloads data. The legacy application still does so without a checksum. |
| S6 | Fixed for the new backend. In the legacy application, analysis time is now linear, but there are still no rate limits. |
| S10 | Fixed for the new backend. The legacy API still allows every origin. |
| T2 | Fixed for the new code. Legacy code is covered by tests in CI, but not by linting or typing. |
| T7, T8 | Do not apply to the new backend. In the legacy application, T7 remains and only failures are logged. |
| S12 | Open. No fixed `pillow` release exists yet. CI ignores this one advisory by name, and the new backend does not use `pillow`. |
| Everything else | Open, planned for the phase shown |

## Security

| ID | Severity | Finding | Basis | Phase |
|---|---|---|---|---|
| S1 | High | **Message text can inject markup into `highlighted_html`.** `render_highlighted_html` in `ml_engine/explainability.py` escapes the message, then places URL text in a regular expression *replacement* string, where escape sequences are interpreted again. The Streamlit page renders the result with `unsafe_allow_html`, and the API returns it to clients. | Reproduced: raw markup reaches the returned HTML. Script execution in a browser was not tested. | 1 |
| S2 | High | **No authentication or authorisation.** Anyone who can reach Streamlit can read all history, delete it, or retrain and replace the active model. Anyone who can reach the API can read statistics and submit data. | Reproduced (API), read (Streamlit) | 3 |
| S3 | High | **Raw messages are stored indefinitely by default.** `save_history` defaults to `true` and there is no retention period or per-record deletion. Messages can contain passwords, codes and personal data. | Reproduced | 3 |
| S4 | Medium | **Model files are loaded without an integrity check.** `joblib.load` can execute code, so whoever can write the model file controls the process. | Read | 4 |
| S5 | Medium | **Training data is downloaded without a checksum**, at startup or inside a prediction request. | Read | 1 |
| S6 | Medium | **No rate or resource limits.** A batch can carry about 10 MB of text and runs synchronously. Single-message analysis time grows roughly with the square of the length: 0.06 s at 5,000 characters, 0.20 s at 10,000 and 0.76 s at 20,000 for a worst-case input. | Reproduced (timing), read (limits) | 1 |
| S7 | Medium | **Internal error text is returned to clients** by the 500 handlers in `api/main.py`. | Reproduced | 1 |
| S8 | Medium | **Uploaded dataset filenames are placed in HTML unescaped** on the dashboard, model and settings pages. | Read | Legacy only |
| S9 | Medium | **CSV exports do not neutralise formulas.** A message starting with `=` may run as a formula when the export is opened in a spreadsheet. | Read | 7 |
| S10 | Low | **CORS allows every origin**, and the documented command binds the API to all interfaces. | Reproduced (CORS) | 1 |
| S11 | Low | **The settings page shows absolute server paths.** | Read | Legacy only |
| S12 | Low | **One dependency advisory:** `pillow` 13.0.0, CVE-2026-137940, through Streamlit. No fixed version is listed. | Reproduced (pip-audit) | 1 |

Until S2 and S3 are resolved, run the current application on a trusted machine only and do not expose it to the internet.

No server-side request forgery risk exists today, because the application never fetches the URLs it analyses. That property should be kept.

## Detection defects

| ID | Severity | Finding | Basis | Phase |
|---|---|---|---|---|
| D1 | High | **A backslash inside a URL crashes single-message analysis.** The API returns 500. Same cause as S1. An attacker can use it to avoid getting a verdict. | Reproduced | 1 |
| D2 | High | **A malformed bracketed host such as `http://[abc` rejects the analysis**, and one such message fails an entire batch. | Reproduced | 1 |
| D3 | High | **Trailing punctuation defeats domain checks.** `http://evil.xyz` is flagged, but `http://evil.xyz.` at the end of a sentence is reported as having no suspicious pattern. | Reproduced | 1 |
| D4 | High | **Links without a scheme are ignored.** `bit.ly/win-5000`, which appears in the project's own sample CSV, is not detected as a URL. | Reproduced | 1 |
| D5 | Medium | **Brand matching inside URL checks uses substrings.** "first" matches `irs` and "purchase" matches `chase`, so ordinary messages with an HTTP link are flagged as brand impersonation. | Reproduced | 4 |
| D6 | Medium | **Subdomain depth counts dots.** `www.bbc.co.uk` is flagged as having excessive subdomains. | Reproduced | 4 |
| D7 | Medium | **Only dotted IPv4 hosts are recognised.** IPv6 and integer-form addresses are reported as unremarkable. | Reproduced | 4 |
| D8 | Medium | **The channel has no effect on the model.** "Email" is scored by the same SMS-trained model, with nothing telling the user. The bulk scanner also ignores the `channel` column in its own sample file. | Reproduced (score), read (bulk) | 4 |
| D9 | Low | **Any non-demo model is labelled "UCI SMS Dataset" and "Production Public Dataset"**, including models trained on an uploaded CSV. | Read | Legacy only |

## Machine learning

| ID | Severity | Finding | Basis | Phase |
|---|---|---|---|---|
| M1 | High | **Duplicate messages leak between splits.** With the UCI data, 142 of 1,115 test messages (12.7%) also appear in training after cleaning, including 39 of 149 spam messages (26%). The README claimed zero leakage. Removing duplicates lowers F1 from 0.952 to 0.946, so the effect is small here, but the claim was wrong. | Reproduced | 4 |
| M2 | Medium | **"Confidence" is the larger class probability and is not calibrated.** Balanced class weights shift it further from real frequencies. | Read | 4 |
| M3 | Medium | **Dataset download failures are swallowed**, and the application silently trains on 70 messages. The result is marked as a demo model, but no error is logged. | Reproduced | 1 |
| M4 | Medium | **Artifacts are not versioned.** Each training run overwrites the previous file. Library versions, a data fingerprint and a checksum are not recorded. | Read | 4 |
| M5 | Medium | **Training depends on a deprecated option.** scikit-learn 1.10 warns that `C` on `LogisticRegression` will be removed in 1.14, and `requirements.txt` has no upper bound. | Reproduced | 1 |
| M6 | Low | **Quoted messages are merged while loading.** The default quote handling yields 5,572 of 5,574 rows. | Reproduced | 4 |

## Technical debt

| ID | Finding | Basis | Phase |
|---|---|---|---|
| T1 | Tests depend on local state. One fails on a fresh clone, endpoint tests call functions directly instead of sending HTTP requests, and some touch the real database file. | Reproduced | 1 |
| T2 | No CI, linter, formatter or type-checker configuration. | Read | 1 |
| T3 | Dependencies have lower bounds only, with no lockfile, and test tools are mixed with runtime packages. | Read | 1 |
| T4 | `ml_engine` imports the database layer, so inference cannot be deployed or tested on its own. | Read | 4 |
| T5 | `predict_message` and `predict_batch` duplicate their logic, and their results already differ: only the first returns `highlighted_html`. | Read | 4 |
| T6 | NLTK is a dependency, but only unused helpers and one test reach it. `python-multipart` is unused. | Read | 1 |
| T7 | `init_db()` runs on every query, and totals are kept in two places that can drift apart. | Read | Replaced by 1 |
| T8 | There is no logging anywhere in the application. | Read | 1 |
| T9 | Streamlit warns that `use_container_width` is past its announced removal date. An upgrade may break the legacy pages, so pin the version. | Reproduced | 1 |

## Documentation gaps

- No `CONTRIBUTING.md`, `SECURITY.md` or `CODE_OF_CONDUCT.md`.
- No Docker, environment variable, migration or deployment documentation.
- The README lists screenshots that do not exist.
- The README said the test suite passes without mentioning that a model must be trained first. Corrected in Phase 0.
- The README described the API as production-ready and preprocessing as NLTK-based. Corrected in Phase 0.
