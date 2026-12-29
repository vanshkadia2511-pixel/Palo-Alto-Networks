# Senior Project Audit Report (Mode E & Mode F Verification)

**Project:** Employee Engagement, Satisfaction, and Burnout Diagnostic Analysis at Palo Alto Networks  
**Auditor Role:** `senior-project-auditor` (Quality, Data/Analytics, Security, Architecture & Release Readiness)  
**Audit Scope:** Full repository inspection (`app.py`, `src/*.py`, `tests/*.py`, `scripts/*.py`, `Palo Alto Networks.csv`, `docs/*.md`), automated lint (`ruff`), automated unit/chart/Streamlit `AppTest` execution (`pytest`), live headless Chrome CDP verification (`scripts/verify_live_browser.py`), and verified statistical artifact generation (`assets/verified_metrics_summary.json`).

---

## 1. Overall Project Health

The project is **architecturally clean, mathematically deterministic, lint-verified, and test-validated** across core ingestion, normalization, KPI computation, all 22 Plotly charts, statistical hypothesis testing, secondary workforce context dimensions, and interactive dashboard filtering. During build and boost/recheck cycles, Streamlit `use_container_width` deprecations (`width="stretch"`), Plotly title/legend overlaps caught in live Chrome screenshots, `DistanceFromHome == 0` / constant-income `qcut` boundary risks, external citation inaccuracies (`ISC2`/`Gartner`), and missing Module 2/3/4 visuals were systematically resolved.

**Current Readiness Status:** Ready for local execution, stakeholder review, and portfolio/submission delivery (`16 / 16` automated tests passing, `ruff` clean, zero Streamlit deprecation notices). Live headless Chrome CDP verification (`scripts/verify_live_browser.py`) directly verified the initial render, all 5 diagnostic tabs (`9+18+30+6+3` Plotly SVGs across all 22 charts), Tab 3 demographic/education/performance expander tables, Tab 4 `Download Action Roster (CSV)` download (`552` rows, all `PAN-*` de-identified IDs), live `OverTime = Yes` filtering, `Reset Filters`, sidebar `st.file_uploader` edge-case (`10`-row CSV with missing/blank/invalid/zero values) & invalid-schema CSV upload/clear recovery flows, zero console/JS/HTTP errors, and all 6 captured screenshots (`assets/screenshots/01`–`06`), with zero KPI label truncation or dual-axis label collisions. Only remote GitHub repository setup and public Streamlit Community Cloud URL remain `[NEEDS INPUT]`.

---

## 2. Client Requirement Compliance

| Client Requirement | Expected Behaviour | Actual Implementation | Status | Required Action |
|---|---|---|---|---|
| Step 1: Data Validation & Normalization | Validate `1–4` ordinal scales, handle missing satisfaction, normalize scores | `src/data_loader.py` validates 31 required columns, clips out-of-range ordinals, median-imputes nulls with `Imputed_Satisfaction_Flag`, sanitizes blank categoricals & negative tenure/distance, computes `[0, 100]` and Z-scores | `COMPLETE` | None |
| Step 2: Engagement Index Construction | Combine `JobInvolvement`, `JobSatisfaction`, `EnvironmentSatisfaction`, `RelationshipSatisfaction` | `src/metrics.py` (`enrich_diagnostic_metrics`) builds `Engagement_Raw_Mean`, `Engagement_Index` (`0–100`), and `Engagement_Z_Score` | `COMPLETE` | None |
| Step 3: Burnout Risk Identification | Flag `OverTime = Yes` & `WorkLifeBalance <= 2`; assign `Low / Medium / High` | `src/metrics.py` computes `Burnout_Risk_Level` (`Low`, `Medium`, `High`) and `Burnout_Risk_Score` (`0–100`) | `COMPLETE` | None |
| Step 4: Workload & Stress Analysis | Compare across OverTime, Travel frequency, Commute distance | Module 2 visualizes `OverTime vs. Non-Overtime`, `Workload Stress Indicator (0–100)` gradient, `Travel_Label`, and `Commute_Band` (all including Engagement Index) | `COMPLETE` | None |
| Step 5: Career-Stage Engagement Analysis | Engagement by `JobLevel`, `YearsAtCompany`, `YearsInCurrentRole`, stagnation | Module 3 visualizes `JobRole`, dual-axis `JobLevel` & `Tenure_Band`, `Role_Tenure_Band`, `Promotion_Gap_Band`, `Stagnant vs. Non-Stagnant`, plus secondary context (`YearsWithCurrManager`, `TrainingTimesLastYear`, `StockOptionLevel`, `MonthlyIncome`, `Gender`, `PerformanceRating`, `Education`) | `COMPLETE` | None |
| Step 6: Engagement vs. Attrition (Contextual) | Compare stayed vs. left without predictive churn focus | Module 5 + Mann-Whitney U & Chi-Square validation (`compute_statistical_tests` + `compute_secondary_statistical_tests`) | `COMPLETE` | None |
| All 5 KPIs | Engagement Index, Burnout Risk Score, WLB Index, Stability Score, Workload Stress | Implemented with bounded `[0, 100]` and `1–4` formulations in `src/metrics.py` | `COMPLETE` | None |
| Streamlit Modules (4 Core + Controls) | Overview, Burnout, Career Stage, Manager Action Panel (with charts/triage) + Dept/Role/OT/Threshold/Tenure | `app.py` & `src/dashboard_sections.py` implement all 4 modules (including hotspot & gap charts in Module 4) + Module 5 audit + all 5 sidebar controls + Reset; all 5 tabs visually verified in live Chrome | `COMPLETE` | None |
| Deliverables: Research Paper & Gov Exec Summary | Formal EDA paper + Executive Summary for Government Stakeholders | `docs/RESEARCH_PAPER.md` & `docs/EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md` updated with all verified figures & canonical URLs | `COMPLETE` | Export to PDF if required by submission portal |

---

## 3. Project Strengths

1. **Clean Separation of Concerns:** Configuration (`src/config.py`), ingestion/normalization (`src/data_loader.py`), pure analytics (`src/metrics.py`), 22 Plotly builders (`src/charts.py`), and Streamlit UI (`src/dashboard_sections.py`) are cleanly decoupled.
2. **Mathematical Consistency:** `Burnout_Risk_Score` (`0–100`) aligns monotonically with `Low / Medium / High` tiers (`Low: 0–16.7`, `Medium: 33.3–66.7`, `High: 83.3–100.0`), and `Satisfaction_Stability_Score` uses the exact theoretical maximum 4-item population standard deviation (`1.5`) on `[1, 4]`.
3. **Edge-Case & Empty-State Safety:** Empty filter selections, `DistanceFromHome == 0`, constant `MonthlyIncome` subsets (`qcut` fallback), missing ordinal/text values, out-of-bounds survey integers, missing CSV columns, and sub-threshold statistical sample sizes (`n < 5`) are guarded explicitly.
4. **Automated Verification & Reproducible Artifacts:** All reported document statistics derive directly from `scripts/generate_analysis_artifacts.py` (`assets/verified_metrics_summary.json` + 6 static PNGs in `assets/charts/`), verified by `pytest` (`16 passed`) and full live headless Chrome CDP inspection.

---

## 4. Critical Problems

- **Confirmed P0 Bugs Remaining:** `0` confirmed in code, analytics, or live UI layout/interaction flows.
- **Remaining External / Deployment Items (`MISSING` / `[NEEDS INPUT]`):** Local folder is not yet initialized as a Git repository (`git status` fails), and public GitHub remote / Streamlit Community Cloud hosting URLs await user direction (`[NEEDS INPUT]`; `gh` CLI is authenticated under `vanshkadia2511-pixel`, with no repository published yet for this project).

---

## 5. Weaknesses and Missing Components

1. **Data Provenance Constraint:** `Palo Alto Networks.csv` mirrors a standard 1,470-record HR benchmark schema (`Laboratory Technician`, `Healthcare Representative`) with `PerformanceRating` restricted to `{3, 4}`. Disclosed transparently in all reports.
2. **Cross-Sectional Limitation:** Without longitudinal `Wave_Date` or `Employee_UUID` keys, individual engagement trajectories over time cannot yet be tracked.
3. **Public Deployment & Git Remote:** Local repository has no remote GitHub URL or Streamlit Community Cloud deployment configured (`[NEEDS INPUT]`).

---

## 6. Code Quality Report

- **Linter Status (`ruff check src app.py tests scripts`):** `All checks passed!` (`0` errors).
- **Fixes Applied During `/boost` Recheck (Mode F):**
  - Replaced all `use_container_width=True` calls across `app.py` and `src/dashboard_sections.py` with `width="stretch"` (and bumped `requirements.txt` to `streamlit>=1.50.0`), eliminating all 19 Streamlit deprecation warnings.
  - Fixed Plotly title-vs-legend overlap discovered in live Chrome screenshot `01_engagement_overview.png` (`_BASE_LAYOUT` `t=92`, left-aligned title & legend with empty legend title).
  - Hardened `src/data_loader.py` (`Imputed_Satisfaction_Flag` scope, blank categorical text fallback, negative distance/tenure clipping, pre-existing `Employee_ID` handling) and `src/metrics.py` (`DistanceFromHome == 0` in `Commute_Band`, safe `Income_Quartile` fallback on constant/tiny subsets, grammar fix in `Recommended_HR_Focus`, secondary dimension enrichments & tests).
  - Removed dead `commute_df` parameter from `chart_workload_stress_drivers` and upgraded `JobLevel` / `Tenure_Band` / `Promotion_Gap` / `Role_Tenure` / `Manager_Tenure` / `Income` visuals to clean dual-axis subplots (`make_subplots`).
  - Resolved all 5 visual layout defects spotted during live Chromium inspection: fixed `[data-testid="stMetricLabel"]` CSS selector (`app.py`) eliminating ellipsis truncation on `Work-Life Balance Index` and `Workload Stress Indicator`, separated dual-axis `primary_y` inside-bar text from `secondary_y` line labels (`src/charts.py`), shortened clipped chart titles, expanded `Top Segment Intervention Priority Ranking` horizontal margin/range (`src/charts.py`), and aligned histogram `Alert Threshold` / `Cohort Mean` vertical offsets.
  - Corrected external citation paraphrase inaccuracies in `docs/RESEARCH_PAPER.md`, `docs/PRESENTATION_AND_VIDEO_GUIDE.md`, and `docs/AUDIT_REPORT.md` after direct verification of live primary sources (WHO `200 OK`, CDC/NIOSH `200 OK` in Chrome, Gallup 2026 `200 OK`, ISC2 Dec 2026 `200 OK`, Gartner Peer Community PDF `200 OK` visual inspection correcting `62%` -> `56%` team burnout / `50%` quitting / `73% vs. 21%` observation vs. self-disclosure, SHRM ROI calculator `200 OK` in Chrome despite `requests` TLS failure, and HHS URL confirmed via indexed HHS/NIH search while EdgeSuite WAF returns `Access Denied` to automated requests).
  - Updated `tests/test_app_smoke.py` to test constant-tenure, unseen-department, file-clear, and invalid-schema CSV flows directly via Streamlit `AppTest.file_uploader`, and updated `scripts/verify_live_browser.py` `_clear_sidebar_upload` to target Streamlit 1.69's `[data-testid="stFileChipDeleteBtn"] button` selector.

---

## 7. Testing and Validation Report

| Check | Command | Scope | Result | Notes |
|---|---|---|---|---|
| Static Lint | `.\.venv\Scripts\ruff.exe check src app.py tests scripts` | All Python modules, scripts & tests | **PASS** (`All checks passed!`) | Re-run after final edits |
| Unit Tests (Loader) | `.\.venv\Scripts\python.exe -m pytest tests/test_data_loader.py -v` | Schema check, imputation, blank categoricals, negative bounds | **4 / 4 PASS** | Verified against `Palo Alto Networks.csv` |
| Unit Tests (KPIs & Context) | `.\.venv\Scripts\python.exe -m pytest tests/test_metrics.py -v` | All 5 KPIs, burnout tiers, stability extremes, empty df, `0` distance, constant income, SciPy tests | **6 / 6 PASS** | Verified exact figures |
| Unit Tests (Charts) | `.\.venv\Scripts\python.exe -m pytest tests/test_charts.py -v` | All 22 Plotly chart builders + empty DataFrame guards | **2 / 2 PASS** | Added in `/boost` pass |
| Integration Smoke Tests | `.\.venv\Scripts\python.exe -m pytest tests/test_app_smoke.py -v` | Full `app.py` render, 5 KPIs, filters, Reset, `AppTest.file_uploader` constant-tenure/custom-dept/bad-schema flows | **4 / 4 PASS** | Executed via `AppTest` |
| Full Suite Combined | `.\.venv\Scripts\python.exe -m pytest -v` | Total test suite | **16 / 16 PASS** | Re-run after final edits |
| Live Browser CDP Audit | `.\.venv\Scripts\python.exe scripts\verify_live_browser.py` | Live `1440×960` headless Chrome render, all 5 tabs, 22 plots, Tab 3 expander, Tab 4 CSV download, OverTime filter, Reset, edge-case & invalid-schema CSV uploads, console/HTTP logs | **PASS** | Verified all 5 tabs (`9+18+30+6+3` SVGs), Tab 3 expander, Tab 4 CSV download (`552` rows, all `PAN-*`), OverTime filter + Reset, upload/clear recovery (`10` -> `1,470`, bad schema error -> `1,470`), `0` console/JS/HTTP errors, `0` deprecations, and inspected all 6 screenshots (`01`–`06`) |

---

## 8. Security and Risk Report

| Risk | Severity | Probability | Business Impact | Mitigation Implemented / Recommended |
|---|---|---|---|---|
| Misuse of burnout/engagement flags for punitive HR action | **HIGH** | Medium | Employee distrust, survey gaming, legal/ethical exposure | Explicit non-predictive framing, `Attrition` isolated to Step 6 context, Manager Action Panel framed for supportive workload rebalancing |
| Uploaded malformed or unexpected CSV schema | **MEDIUM** | Medium | Dashboard crash or misleading calculations | `load_raw_dataframe` validates all 31 required columns; `app.py` surfaces `report.is_valid` / imputation banners and handles empty filtered cohorts gracefully |
| PII exposure in exported manager rosters | **MEDIUM** | Low | Privacy violation in shared action lists | Source data contains zero PII; deterministic synthetic `Employee_ID` (`PAN-0001`..`PAN-1470`) generated on load |
| Misinterpretation of benchmark role taxonomy as live Palo Alto telemetry | **MEDIUM** | High | Flawed executive resource allocation | Documented prominently in `README.md`, `RESEARCH_PAPER.md`, and `EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md` |
| Dependency CVEs over time | **LOW** | Low | Vulnerable Streamlit/Tornado/Pillow sub-packages | Pin/audit dependencies in `requirements.txt` and run `pip-audit` periodically in CI |

---

## 9. Performance and Architecture Report

- **Caching:** `app.py` wraps dataset ingestion, validation, normalization, and metric enrichment inside `@st.cache_data(show_spinner=False)`.
- **Vectorization:** `src/metrics.py` uses vectorized NumPy/Pandas arithmetic across 1,470 rows with safe edge-case fallbacks (`qcut` -> percentile rank cut).
- **No Unnecessary Infrastructure:** Avoids external SQL databases or heavy ML serving frameworks since the workload is an exploratory/diagnostic HR analytics dataset (`209 KB`).

---

## 10. Industry Benchmark

- **WHO ICD-11 (`QD85`):** Treats burnout as chronic unmanaged workplace stress ([WHO](https://www.who.int/news/item/28-05-2019-burn-out-an-occupational-phenomenon-international-classification-of-diseases)).
- **CDC / NIOSH *Total Worker Health®* & WellBQ:** Advocates structural organizational fixes over individual resilience training ([CDC/NIOSH](https://www.cdc.gov/niosh/twh/)).
- **U.S. Surgeon General Workplace Mental Health Framework:** Aligns with *Work-Life Harmony*, *Connection and Community*, *Opportunities for Growth*, and *Worker Voice and Equity* ([HHS](https://www.hhs.gov/surgeongeneral/reports-and-publications/workplace-well-being/index.html); URL and framework verified via indexed HHS/NIH sources, direct automated HTTP blocked by EdgeSuite WAF).
- **ISC2, Gartner, Gallup & SHRM:** Cybersecurity & workforce benchmarks (`77%` moderate-to-high stress per ISC2 2026; `56%` of `n=144` leaders reporting team burnout & `50%` of `n=80` seeing burnout quitting per Gartner Peer Community PDF; `20%` global engagement & `40%` daily stress per Gallup 2026 edition; `6–9 months` salary replacement cost per SHRM ROI calculator, verified in Chrome) substantiate proactive diagnostics.

---

## 11. Improvement Opportunities & 12. Client Proposal

| Improvement | Category | Business Benefit | Technical Requirement | Complexity / Cost | Priority |
|---|---|---|---|---|---|
| Calibrate role taxonomy & survey waves to internal HRIS | Recommended | Replaces benchmark roles with real security org structure | Quarterly longitudinal CSV export with anonymized employee hash | Medium / Free | **P1** |
| Initialize Git repo & publish to GitHub / Streamlit Cloud | Release | Enables version control and live stakeholder URL sharing | `git init`, push to GitHub, connect Streamlit Community Cloud (`[NEEDS INPUT]`) | Trivial / Free | **P1** |
| Add `pip-audit` & GitHub Actions CI workflow | Recommended | Automated lint, test, and CVE gate on every PR | `.github/workflows/ci.yml` | Low / Free | **P2** |
| Optional multi-wave longitudinal trend tab | Optional | Track whether HR interventions lower Burnout Risk quarter-over-quarter | Timestamped survey column (`Survey_Quarter`) | Medium / Free | **P2** |
| Department-level aggregate authentication / RBAC | Future Dev | Restricts row-level action rosters to authorized HRBPs | SSO / Streamlit OAuth or cloud deployment auth | Medium-High | **P3** |

---

## 13. Implementation Roadmap

- **P0 (Complete):** Core data validation, 5 KPIs, all 4 core Streamlit modules + charts/triage + filters, secondary context dimensions, zero deprecation warnings, unit/chart/`AppTest` checks, lint pass, live 5-tab Chromium verification + screenshots, research & government docs.
- **P1 (Immediate User Finish):** Push repository to GitHub, deploy to Streamlit Community Cloud (if public URL required), and record Part A demo + Part B feedback videos.
- **P2 (Next Iteration):** Add GitHub Actions CI (`pytest` + `ruff`) and ingest multi-quarter survey exports when longitudinal data becomes available.

---

## 14. Final Readiness Assessment Scorecard

| Dimension | Score (`/ 10`) | Evidence Basis |
|---|---:|---|
| Requirement Compliance | `9.5 / 10` | All methodology steps (1–6), 5 KPIs, 4 dashboard modules + charts/triage, secondary dimensions, filters, and 3 written deliverables implemented |
| Functional Correctness | `9.5 / 10` | `16 / 16` automated unit, chart & `AppTest` assertions passing against `Palo Alto Networks.csv` |
| Code Quality | `9.5 / 10` | Modular `src/` layout, typed interfaces, docstrings, `ruff check` zero errors, zero Streamlit deprecation warnings |
| Testing | `10.0 / 10` | `16 / 16` unit/chart/`AppTest` tests + full live Chrome CDP pass verifying all 5 tabs (`01`–`06` screenshots inspected), Tab 3 expander, Tab 4 CSV download, `st.file_uploader` edge-case/invalid-schema flows, OverTime toggle, Reset, and `0` console/HTTP errors |
| Security & Privacy | `9.0 / 10` | Zero PII stored, deterministic anonymized IDs, graceful CSV validation, non-punitive design |
| Performance | `9.0 / 10` | `@st.cache_data` + vectorized metrics; fast sub-second slice updates on `1,470` records |
| Architecture | `9.5 / 10` | Clean separation between config, loader, pure KPI engine, Plotly charts, and Streamlit UI |
| User Experience | `9.5 / 10` | Verified live dark telemetry UI, clean dual-axis bar/line separation, untruncated KPI labels, interactive sidebar filters, CSV export |
| Maintainability | `9.5 / 10` | Reproducible `scripts/generate_analysis_artifacts.py` + `verify_live_browser.py` + `pyproject.toml` + tests |
| Business Value | `9.5 / 10` | Surfacing "Engaged Overwork" (`60.1` Eng + `33.3%` attrition), `4.3% -> 41.9%` stress gradient, and `32.3%` manager-transition attrition |
| Deployment Readiness | `8.5 / 10` | Local `.venv` ready, `requirements.txt` (`streamlit>=1.50.0`) updated, `gh` CLI authenticated (`vanshkadia2511-pixel`); local `.git`, public remote URL & Streamlit Cloud deployment await user target (`[NEEDS INPUT]`) |
