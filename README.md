# 🛡️ Employee Engagement, Satisfaction & Burnout Diagnostic Analysis — Palo Alto Networks

> **Shifting People Analytics from Reactive Attrition Tracking to Preventive Employee Experience Diagnostics.**

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Live%20Demo-FF4B4B?logo=streamlit&logoColor=white)](https://palo-alto-networks-f2nhhdwf3vgiqqqgbfugxz.streamlit.app/)
[![Tests](https://img.shields.io/badge/pytest-37%20passed-34D399)](#testing-and-quality)
[![Ruff](https://img.shields.io/badge/lint-ruff%20passing-34D399)](#testing-and-quality)
[![pip-audit](https://img.shields.io/badge/security-1%20waived%20CVE-FBBF24)](#testing-and-quality)

An interactive **Streamlit Diagnostic Application**, **Research Paper**, and **Government Stakeholder Executive Brief** built to uncover early-warning burnout risk, workload stress, cross-dimension satisfaction gaps, career-stagnation patterns, and manager-transition hotspots across **`1,470` employee records** (`Palo Alto Networks.csv`).

---

## Quick Navigation

- [Live Dashboard Preview](#live-dashboard-preview)
- [Project Overview](#project-overview)
- [Problem → Solution → Value](#problem--solution--value)
- [Key Performance Indicators (KPIs)](#key-performance-indicators-kpis)
- [Verified Findings & Visual Charts](#verified-findings--visual-charts)
- [How It Works & Architecture](#how-the-project-works--architecture)
- [Dashboard Modules & Filters](#dashboard-modules--interactive-controls)
- [Sample Input & Output](#sample-input--output-verified-from-palo-alto-networkscsv)
- [Project Folder Structure](#project-folder-structure)
- [Installation & Quick Start](#installation--quick-start)
- [Testing and Quality](#testing-and-quality)
- [Documentation & Deliverables](#documentation--deliverables)
- [Limitations, Privacy & Data Provenance](#limitations-privacy--data-provenance)

---

## Live Dashboard Preview

*(Captured directly from the live running Streamlit app in headless Chrome at `1440×960` desktop and `390×844` mobile, dark theme, via `scripts/verify_live_browser.py` (`Exit 0`) with zero console/JS/HTTP errors, custom KPI cards (zero misleading arrows), WCAG 2.2 AA palette & heatmap labels, `st.segmented_control` sub-views, `st.column_config` business tables, and `10MB per file • CSV` upload limit inside collapsed sidebar expanders.)*

| Engagement Overview (`n = 1,470`) | Burnout — Overtime & Stress |
|---|---|
| ![Engagement Overview Live Dashboard](assets/screenshots/01_engagement_overview.png) | ![Burnout Overtime and Stress](assets/screenshots/02_burnout_overtime_stress.png) |

| Burnout — Travel & Commute | Roles & Seniority |
|---|---|
| ![Burnout Travel and Commute](assets/screenshots/02b_burnout_travel_commute.png) | ![Roles and Seniority](assets/screenshots/03_career_roles_seniority.png) |

| Promotion & Stagnation | Manager, Training & Pay Context |
|---|---|
| ![Promotion and Stagnation](assets/screenshots/03b_career_promotion_stagnation.png) | ![Manager Training and Pay](assets/screenshots/03c_career_manager_training_pay.png) |

| Manager Action Panel & Priority Triage | Contextual Attrition & Data Audit |
|---|---|
| ![Manager Action Panel](assets/screenshots/04_manager_action_panel.png) | ![Contextual Attrition and Audit](assets/screenshots/05_contextual_audit.png) |

| Interactive OverTime Filter Active (`n = 416`) | Mobile Overview (`390×844`, non-blocking sidebar) |
|---|---|
| ![OverTime Filter Live Dashboard](assets/screenshots/06_overtime_filter_active.png) | ![Mobile Overview](assets/screenshots/mobile_01_overview.png) |

---

## Project Overview

In high-pressure technology and cybersecurity environments, losing key talent is rarely sudden—it follows sustained overtime, eroded work-life balance, and declining role or environment satisfaction. Rather than building an opaque attrition predictor used *after* burnout takes hold, this solution gives HR Business Partners, team managers, and policy leaders **transparent, early-warning diagnostics** across five core KPIs and four core dashboard modules (plus contextual statistical validation).

### Problem → Solution → Value

| Organizational Problem | Implemented Solution | Verified Diagnostic Value |
|---|---|---|
| No unified engagement health metric | Composite **Engagement Index (`0–100`)** combining Involvement, Job, Environment, and Relationship scores | Detects low-engagement cohorts (`353` employees `< 45.0`) and silent leadership dips (`Research Director`: `55.5`) |
| Blind spot around overworked "engaged" staff | **Burnout Risk Score (`0–100`)** & tiering (`OverTime = Yes` + `WorkLifeBalance <= 2`) | Reveals High-Burnout staff (`n=126`) score `60.1` on Engagement yet face **`33.3%` contextual attrition** (`3.65×` Low Risk) |
| Hidden single-domain dissatisfaction | **Satisfaction Stability Score (`0–100`)** measuring cross-dimension spread | Spots acute local friction (`45.3` mean stability; `~39%` low ratings in Environment/Relationships) |
| Unquantified workload & transition strain | **Workload Stress Indicator (`0–100`)** + manager/training context views | Exposes `4.3% → 41.9%` attrition gradient across stress tiers and `32.3%` departure during new-manager transitions (`0 yrs`) |
| Reactive post-exit interventions | **Manager Action Panel** with priority charts, dynamic threshold slider & CSV export | Surfaces **`23` P1 Critical** and **`433` P2 High Priority** alerts for immediate supportive workload balancing |

---

## Key Performance Indicators (KPIs)

All KPIs are computed deterministically in [`src/metrics.py`](src/metrics.py) over validated data from [`src/data_loader.py`](src/data_loader.py) (`n = 1,470` records):

| KPI | Organization Baseline | Formula & Scale |
|---|---:|---|
| **Engagement Index** | **`57.4 / 100`** (`2.72 / 4.00`) | Mean normalized `[0–100]` score across `JobInvolvement`, `JobSatisfaction`, `EnvironmentSatisfaction`, `RelationshipSatisfaction` |
| **Burnout Risk Score** | **`34.8 / 100`** (`126` High Risk = `8.6%`) | `50 × I(OverTime == Yes) + 50 × ((4 - WorkLifeBalance) / 3)` |
| **Work-Life Balance Index** | **`2.76 / 4.00`** (`58.7 / 100`) | Mean `WorkLifeBalance` ordinal rating (`1 = Poor` to `4 = Excellent`) |
| **Satisfaction Stability Score** | **`45.3 / 100`** | `(1 - pstdev(4 engagement dims) / 1.5) × 100` (`100` = completely uniform across all 4 dimensions) |
| **Workload Stress Indicator** | **`38.7 / 100`** (`28.3%` OverTime) | `(0.60 × OverTime + 0.40 × Travel_Factor) × 100` (`Non-Travel=0`, `Rarely=0.5`, `Frequently=1.0`) |

---

## Verified Findings & Visual Charts

*(Charts generated directly from `Palo Alto Networks.csv` via [`scripts/generate_analysis_artifacts.py`](scripts/generate_analysis_artifacts.py).)*

1. **The "Engaged Overwork" Paradox (`OverTime × Work-Life Balance`):**
   High-Burnout employees (`OverTime = Yes` & `WorkLifeBalance <= 2`, `n = 126`) record `33.3%` contextual attrition (`45.5%` when `WLB = 1`, `n = 22`) compared with `9.1%` in Low Burnout (`n = 756`), even though their Engagement Index (`60.1`) sits *above* the company average (`57.4`).
2. **Nearly 10× Attrition Gradient on Workload Stress:**
   Across the six `Workload Stress Indicator` levels (`0 → 100`), contextual turnover rises monotonically from **`4.3%`** (`Score 0`, `n = 115`) to **`41.9%`** (`Score 100`, `OverTime = Yes` + `Travel Frequently`, `n = 86`), while long commutes (`16+`, `n = 329`) elevate attrition to `20.7%`.
3. **Role, Stagnation & Manager-Transition Hotspots:**
   - **Research Scientists (`n = 292`):** Highest overtime share (`33.2%`), lowest WLB (`2.68`), and highest High-Burnout prevalence (`11.0%`).
   - **Research Directors (`n = 80`):** Lowest Engagement Index (`55.5`) and highest `< 45` alert share (`31.3%`) despite low turnover (`2.5%`)—indicating **silent disengagement**.
   - **Promotion Lag & Manager Transitions:** Staff `5+ yrs` without promotion (`n = 260`) drop to `43.3` Satisfaction Stability, while employees in year `0` with a new manager (`n = 263`) record `32.3%` contextual attrition vs. `12.6%` for `1+ yrs` (`p = 6.69e-15`).
4. **Statistical Validation (Contextual Stayed vs. Left):**
   Departed employees (`n = 237`) scored `50.42` vs. `58.79` Engagement (`Mann-Whitney U = 182,951.0, p = 5.84e-10`) and `53.6%` vs. `23.4%` OverTime (`Chi-Square = 87.56, p = 8.16e-21`). Per-dimension Mann-Whitney U tests (`dimension_statistical_tests`) confirm statistically significant Stayed vs. Left differences (`p < 0.05`) on `JobInvolvement`, `JobSatisfaction`, `EnvironmentSatisfaction`, and `WorkLifeBalance` (`p = 4.65e-02`), while `RelationshipSatisfaction` is **not** significant (`p = 1.02e-01`).

| Burnout Matrix (`OverTime × WLB`) | Burnout Tiers & Contextual Attrition |
|---|---|
| ![Burnout Matrix Heatmap](assets/charts/01_burnout_matrix_heatmap.png) | ![Burnout Tiers and Attrition](assets/charts/04_burnout_tiers_and_attrition.png) |

| Job Role Burnout Exposure | Contextual Stayed vs. Left Dimensions |
|---|---|
| ![Job Role Burnout Exposure](assets/charts/03_jobrole_burnout_exposure.png) | ![Stayed vs Left Dimensions](assets/charts/02_stayed_vs_left_dimensions.png) |

| Workload Stress Gradient & Commute Impact | Promotion Lag & Manager Tenure Transition |
|---|---|
| ![Workload Stress and Commute](assets/charts/05_workload_stress_and_commute.png) | ![Career Stagnation and Manager Tenure](assets/charts/06_career_stagnation_and_manager_tenure.png) |

---

## How the Project Works & Architecture

```mermaid
flowchart LR
    CSV["Palo Alto Networks.csv<br/>(1,470 rows × 31 cols)"] --> Loader["src/data_loader.py<br/>Schema Validation, Missing Imputation,<br/>0-100 & Z-Score Normalization"]
    Loader --> Engine["src/metrics.py<br/>5 KPIs, Burnout Tiers,<br/>Stagnation Flags & SciPy Tests"]
    Engine --> Charts["src/charts.py<br/>22 Interactive Plotly Figures"]
    Engine --> UI["src/dashboard_sections.py<br/>4 Core Modules + Audit Tab + CSV Export"]
    Charts --> App["app.py<br/>Streamlit App & Global Sidebar Filters"]
    UI --> App
    Engine --> Batch["scripts/generate_analysis_artifacts.py<br/>Verified JSON & 6 Static PNG Charts"]
```

### Technology Stack

| Component | Technology | Role in Project |
|---|---|---|
| Frontend / App | **Streamlit (`>=1.50`)** | Interactive web dashboard (`width="stretch"` layout, `@st.cache_data` caching, sidebar controls) |
| Data Processing | **Pandas & NumPy** | CSV ingestion, ordinal validation, normalization, and cohort aggregations |
| Statistics | **SciPy (`scipy.stats`)** | Mann-Whitney U and Chi-Square tests for contextual validation |
| Visualization | **Plotly, Matplotlib, Seaborn** | 22 interactive dashboard charts and 6 publication-ready static PNG exports |
| Quality & Testing | **pytest, Ruff, pip-audit & Chrome CDP** | Unit/integration tests, linting, dependency CVE scanning, and headless Chrome DevTools Protocol checks |

---

## Dashboard Modules & Interactive Controls

### Five Diagnostic Views
1. **Engagement Health Overview:** Organization-wide 5-KPI banner, Engagement Index histogram with dynamic threshold marker, 100% stacked ordinal breakdown, and Engagement vs. Satisfaction Stability scatter plot.
2. **Burnout Risk Dashboard:** `Low / Medium / High` tier donut, `OverTime × WorkLifeBalance` risk heatmap, explicit `OverTime vs. Non-Overtime` comparison, `Workload Stress Indicator (0–100)` gradient, travel/commute stress charts, and department risk table.
3. **Role & Career Stage Analysis:** `JobRole` bubble quadrant, dual-axis `JobLevel` & `YearsAtCompany` trends, `YearsInCurrentRole` / `YearsSinceLastPromotion` stagnation charts, plus **Additional Workforce Context** (`YearsWithCurrManager`, `TrainingTimesLastYear`, `StockOptionLevel`, `MonthlyIncome` quartiles, `Gender`, `PerformanceRating`, `Education`).
4. **Manager Action Panel:** Live `P1 Critical`, `P2 High Priority`, and `P3 Preventive Watch` alerts driven by the Engagement Threshold slider, Top Intervention Priority horizontal bar chart, Alert Root-Cause breakdown chart, Department × Role hotspot table, and de-identified CSV roster download.
5. **Contextual Attrition & Data Audit:** Stayed vs. Left dimensional comparison, live core + secondary Mann-Whitney U / Chi-Square p-value tables, **Per-Dimension Mann-Whitney U Tests (Stayed vs. Left, 1–4 Scale)** with rank-biserial effect sizes, and Step 1 data validation audit summary.

### Sidebar User Capabilities
- **Department & Cascading Job Role Filters**
- **Overtime Toggle** (`All` / `Yes (Overtime Only)` / `No (Non-Overtime Only)`)
- **Engagement Alert Threshold Slider** (`0–100`, default `45.0`)
- **Company Tenure Range Selector** (`YearsAtCompany` min–max slider)
- **Reset Filters Button** & **Optional CSV Upload Validator**

---

## Sample Input & Output *(Verified from `Palo Alto Networks.csv`)*

- **Sample Input Row 1 (`Department: Sales`, `JobRole: Sales Executive`):**
  `JobInvolvement=3`, `JobSatisfaction=4`, `EnvironmentSatisfaction=2`, `RelationshipSatisfaction=1`, `WorkLifeBalance=1`, `OverTime="Yes"`, `BusinessTravel="Travel_Rarely"`, `YearsAtCompany=6`, `YearsSinceLastPromotion=0`
- **Computed Diagnostic Output (`PAN-0001`):**
  - `Engagement_Index`: **`50.0 / 100`** *(passes default `< 45` threshold—would be missed by engagement-only surveys)*
  - `Burnout_Risk_Level`: **`High`** (`Burnout_Risk_Score = 100.0 / 100`)
  - `Satisfaction_Stability_Score`: **`25.5 / 100`** (`Primary_Gap_Dimension = "Relationship Sat."`)
  - `Workload_Stress_Indicator`: **`80.0 / 100`**
  - `Alert_Tier`: **`P2 - High Priority`** (`Alert_Triggers = "OverTime + Low WLB (<=2)"`)

---

## Project Folder Structure

```text
Palo Alto Networks/
├── .github/
│   └── workflows/
│       └── ci.yml                                     # GitHub Actions CI: ruff, pytest & scoped pip-audit
├── .streamlit/
│   └── config.toml                                    # Dark UI theme, 10 MB upload limit & telemetry off
├── assets/
│   ├── charts/                                        # 6 verified static PNG visualizations
│   │   ├── 01_burnout_matrix_heatmap.png
│   │   ├── 02_stayed_vs_left_dimensions.png
│   │   ├── 03_jobrole_burnout_exposure.png
│   │   ├── 04_burnout_tiers_and_attrition.png
│   │   ├── 05_workload_stress_and_commute.png
│   │   └── 06_career_stagnation_and_manager_tenure.png
│   ├── screenshots/                                   # Live Chrome desktop (1440×960) & mobile (390×844) captures
│   │   ├── 01_engagement_overview.png
│   │   ├── 02_burnout_overtime_stress.png
│   │   ├── 02b_burnout_travel_commute.png
│   │   ├── 03_career_roles_seniority.png
│   │   ├── 03b_career_promotion_stagnation.png
│   │   ├── 03c_career_manager_training_pay.png
│   │   ├── 04_manager_action_panel.png
│   │   ├── 05_contextual_audit.png
│   │   ├── 06_overtime_filter_active.png
│   │   └── mobile_01..05_*.png                        # Stacked mobile KPI viewport captures
│   └── verified_metrics_summary.json                  # Exact computed stats backing all docs
├── docs/
│   ├── AUDIT_REPORT.md                                # Quality, security, data & readiness audit
│   ├── EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md   # Deliverable 3: Policy & regulatory brief
│   ├── PRESENTATION_AND_VIDEO_GUIDE.md                # Learning guide, 7-min script, Q&A, cue cards
│   └── RESEARCH_PAPER.md                              # Deliverable 1: Full EDA & recommendations
├── scripts/
│   ├── generate_analysis_artifacts.py                 # Reproducible chart & metrics exporter
│   └── verify_live_browser.py                         # Automated headless Chrome CDP audit script
├── src/
│   ├── __init__.py
│   ├── charts.py                                      # 22 Plotly figure builders
│   ├── config.py                                      # Schemas, scales, thresholds, palette
│   ├── dashboard_sections.py                          # Modular Streamlit views
│   ├── data_loader.py                                 # Step 1 validation & normalization
│   └── metrics.py                                     # Steps 2-6, 5 KPIs, SciPy tests, alerts
├── tests/
│   ├── test_app_smoke.py                              # Streamlit AppTest integration tests
│   ├── test_charts.py                                 # All 22 chart builders + empty guards
│   ├── test_data_loader.py                            # Ingestion, blank text & imputation tests
│   └── test_metrics.py                                # KPI, context, edge-case & CSV sanitization tests
├── app.py                                             # Streamlit application entrypoint
├── Palo Alto Networks.csv                             # Client-provided HR dataset (1,470 rows)
├── pyproject.toml                                     # Project deps, Ruff & pytest configuration
├── requirements.txt                                   # Runtime dependencies (Streamlit Cloud safe)
├── requirements-dev.txt                               # Dev/test/lint/CDP/pip-audit dependencies
└── README.md
```

---

## Installation & Quick Start

1. **Create and activate a virtual environment (Python 3.10+):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install dependencies:**
   ```bash
   # Runtime only (Streamlit app)
   pip install -r requirements.txt

   # Development, testing, lint, CDP browser check & CVE audit
   pip install -r requirements-dev.txt
   ```
3. **Run the Streamlit dashboard locally:**
   ```bash
   streamlit run app.py
   ```
4. **Open in browser:** Navigate to `http://localhost:8501`.
5. *(Optional)* Regenerate static PNG charts and verified JSON summary:
   ```bash
   python scripts/generate_analysis_artifacts.py
   ```
6. *(Optional)* Run dependency vulnerability scan and live headless Chrome audit (requires `requirements-dev.txt`):
   ```bash
   # Dependency CVE audit on runtime packages (scoped waiver until Pillow > 13.0.0 ships on PyPI)
   pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940

   # Automated headless Chrome CDP verification & screenshot capture
   python scripts/verify_live_browser.py
   ```

---

## Testing and Quality

Run locally using `.venv`:

```bash
# Static lint check
ruff check src app.py tests scripts

# Unit, chart, and Streamlit AppTest suite
pytest tests -v
```

- **Observed Lint Output (`VERIFIED`):** `ruff check src app.py tests scripts` → `All checks passed!` (`Exit 0`).
- **Observed Test Output (`VERIFIED`):** `pytest tests -v` → **`37 passed in 37.47s` (`Exit 0`)** (`tests/test_data_loader.py`: 11, `tests/test_metrics.py`: 10 including CSV export sanitization and unexpected-category `OverTime` label handling, `tests/test_charts.py`: 11 including WCAG 2.2 AA contrast, monotonic travel order, unified legends, donut borders, heatmap cells, and dual-axis non-overlap checks, `tests/test_app_smoke.py`: 5 including KPI reconciliation to `assets/verified_metrics_summary.json` and `st.segmented_control` sub-view switching).
- **WCAG 2.2 AA Contrast Audit (`VERIFIED`):** `python -m tests.test_charts` → **`PASS (>= 4.5:1 text, >= 3.0:1 UI)` (`Exit 0`)** across all `PALETTE`, `BURNOUT_COLORS`, and `OverTime × WLB` heatmap cells (lowest cell contrast `4.83:1`: `#FFFFFF` on `#DC2626`).
- **Dependency Security Audit (`VERIFIED`):** Unfiltered `pip-audit -r requirements.txt` reports `1` unpatched transitive CVE: `pillow 13.0.0` `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9` (`MODERATE`, `CVSS 4.0`, `CWE-190` in `PIL.ImageMath`; no PyPI release `> 13.0.0` yet; upstream fix merged in `python-pillow/Pillow#10641`; zero `ImageMath` references in project code, `streamlit`, or `matplotlib`). Scoped `pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940` returns **`No known vulnerabilities found, 1 ignored` (`Exit 0`)**. See [`docs/AUDIT_REPORT.md`](docs/AUDIT_REPORT.md) for full waiver details.
- **Live Browser Verification (`VERIFIED`):** `python scripts/verify_live_browser.py` (`Exit 0`, headless Chrome CDP `1440×960` desktop + `390×844` mobile) verified custom KPI cards (zero arrows), collapsed sidebar expanders above the fold, `st.segmented_control` sub-views in Tabs 2 & 3, `st.column_config` tables with zero horizontal clipping at `1440×960`, Tab 4 `Download Action Roster (CSV)` export (`552` rows, all `PAN-*` de-identified IDs), Tab 5 per-dimension Mann-Whitney U table, live `OverTime = Yes` filter (`59.5 / 100`, `71.2 / 100`) + `Reset Filters` (`57.4 / 100`), simultaneous invalid-categorical + imputation banners on edge-case CSV upload, invalid-schema recovery, zero console/JS/HTTP errors, and refreshed desktop + mobile screenshots. *(Note: `mobile_02`–`mobile_05` captures show the stacked KPI viewport above the tab bar; below-the-fold mobile chart/table stacking was not individually captured.)*
- **CI Workflow (`.github/workflows/ci.yml`):** Verified green on GitHub Actions at commit `b0c0975` ([Run `53117242852`](https://github.com/vanshkadia2511-pixel/Palo-Alto-Networks/actions/runs/53117242852): `ruff` pass, `37 passed in 19.97s`, scoped `pip-audit` pass).

---

## Documentation & Deliverables

| Deliverable | Path | Purpose |
|---|---|---|
| **Live Streamlit App** | [`app.py`](app.py) | Interactive preventive employee experience diagnostics |
| **Research Paper** | [`docs/RESEARCH_PAPER.md`](docs/RESEARCH_PAPER.md) | Formal EDA, KPI math, statistical findings, and HR recommendations |
| **Government Executive Summary** | [`docs/EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md`](docs/EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md) | Policy, occupational health (WHO/NIOSH/Surgeon General), and privacy governance brief |
| **Senior Audit Report** | [`docs/AUDIT_REPORT.md`](docs/AUDIT_REPORT.md) | Requirements traceability, test evidence, risk register, and readiness scorecard |
| **Presentation & Video Kit** | [`docs/PRESENTATION_AND_VIDEO_GUIDE.md`](docs/PRESENTATION_AND_VIDEO_GUIDE.md) | Beginner-to-technical guide, timed 7-minute video script, Q&A, cue cards |

---

## Limitations, Privacy & Data Provenance

- **Data Provenance:** `Palo Alto Networks.csv` (`1,470` records, `31` fields) has `0` missing values and `0` duplicates. Role titles (`Laboratory Technician`, `Healthcare Representative`, `Manufacturing Director`) match a generalized HR benchmark structure adapted to the Palo Alto Networks case study, and `PerformanceRating` contains only `{3, 4}`. Production cybersecurity rollout should calibrate against internal HRIS & longitudinal quarterly surveys.
- **Privacy, Exports & Upload Hardening:**
  - The source CSV omits direct PII; deterministic anonymized identifiers (`PAN-0001`..`PAN-1470`) are generated strictly for triage.
  - **De-identified Row-Level CSV Export (Not Aggregate-Only):** The Manager Action Panel downloads `palo_alto_burnout_engagement_alerts.csv` at the **individual row level** containing `PAN-*` IDs **plus quasi-identifiers** (`Department`, `JobRole`, `JobLevel`, `YearsAtCompany`, `YearsSinceLastPromotion`) and diagnostic scores. Restrict access to authorized HR/leadership personnel.
  - **CSV Formula-Injection Mitigation (`CWE-1236`):** `_sanitize_csv_for_export()` in [`src/dashboard_sections.py`](src/dashboard_sections.py) prefixes string and categorical cell values starting with `=`, `+`, `-`, `@`, `\t`, `\r`, `\n` (or whitespace followed by `=`, `+`, `-`, `@`) with a leading `'`.
  - **Upload Limit & Telemetry:** [`.streamlit/config.toml`](.streamlit/config.toml) sets `maxUploadSize = 10` MB for optional CSV uploads and `gatherUsageStats = false`.
  - **Ethical Use:** Historical `Attrition` is used solely for contextual validation (Step 6)—never for automated disciplinary scoring or predictive termination profiling.
- **Repository & Deployment:** GitHub Repository: https://github.com/vanshkadia2511-pixel/Palo-Alto-Networks (CI Run [`53117242852`](https://github.com/vanshkadia2511-pixel/Palo-Alto-Networks/actions/runs/53117242852) passing on `b0c0975`) | **Live Dashboard:** https://palo-alto-networks-f2nhhdwf3vgiqqqgbfugxz.streamlit.app/ (`HTTP 200 OK`, verified via headless Chrome render showing the redesigned `b0c0975` UI & `57.4 / 100` KPI baseline).

---

### Design Inspiration & Standards Referenced
- Open-source Streamlit & Python analytics repository architecture patterns (`src/` separation, `.streamlit/config.toml`, `assets/` previews, CI-ready `tests/`).
- World Health Organization ICD-11 (`QD85`), CDC/NIOSH *Total Worker Health®*, and U.S. Surgeon General's *Framework for Workplace Mental Health & Well-Being*.
