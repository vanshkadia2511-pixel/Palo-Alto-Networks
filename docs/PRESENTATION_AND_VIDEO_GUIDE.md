# Project Deep-Dive Learning Guide & Timed Video Presentation Kit

**Project:** Employee Engagement, Satisfaction, and Burnout Diagnostic Analysis at Palo Alto Networks  
**Frameworks Applied:** `ai-project-director` + `project-deep-dive-presenter`  
**Target Video Specification (Default Preset):** `7 minutes` (`07:00`), On-Camera + Live Screen Recording, Client & Technical/Unified Mentor Audience  
*(All figures below are verified directly against `Palo Alto Networks.csv` and `assets/verified_metrics_summary.json`.)*

---

## 1. Project Understanding

### What Problem Does This Project Solve?
Organizations like Palo Alto Networks operate in high-tempo engineering and cybersecurity environments where burnout erodes productivity long before employees hand in resignations. Traditional HR reporting focuses on **lagging attrition rates** after talent has already walked out the door. This project shifts HR from reactive exit tracking to **preventive employee experience diagnostics**, giving managers an interactive early-warning system (`app.py`) plus formal analytical (`docs/RESEARCH_PAPER.md`) and policy (`docs/EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md`) deliverables.

### Who Uses It?
- **HR Business Partners & People Analytics Teams:** Monitor organization-wide Engagement Index, Burnout Risk, and Satisfaction Stability across departments.
- **Department Heads & People Managers:** Use the **Manager Action Panel** to spot low-engagement cohorts (`Engagement Alert Threshold` slider) and prioritize recovery interventions (`P1` / `P2` / `P3`).
- **Executive & Policy Stakeholders:** Review systemic workload, overtime, and career-stagnation drivers supported by statistical tests.

---

## 2. Beginner-Friendly Learning Guide

Imagine managing a high-performance car fleet. Waiting for an engine to break down on the highway (`Attrition = 1`) is far too late and expensive. Instead, you install dashboard gauges:

1. **Engagement Index (`0–100`, current mean `57.4`):** Combines 4 gauges—how involved people feel in work (`JobInvolvement`), how much they like their role (`JobSatisfaction`), workspace quality (`EnvironmentSatisfaction`), and peer/team relationships (`RelationshipSatisfaction`).
2. **Work-Life Balance Index (`1–4`, current mean `2.76`):** Checks whether staff have enough personal recovery time (`1 = Poor`, `4 = Excellent`).
3. **Burnout Risk Score (`0–100`, current mean `34.8`):** Combines **Overtime** (`50` points if `Yes`) plus **Work-Life Balance deficit** (`up to 50` points as WLB drops from `4` to `1`). Anyone with `OverTime = Yes` AND `WorkLifeBalance <= 2` is flagged **High Burnout Risk** (`126` employees = `8.6%`).
4. **Satisfaction Stability Score (`0–100`, current mean `45.3`):** Measures whether an employee's 4 satisfaction scores are balanced or lopsided. Example: Someone scoring `(4, 4, 1, 1)` averages `50.0` Engagement—the exact same average as `(2, 3, 2, 3)`—yet `(4, 4, 1, 1)` gets `0.0` Stability because they love part of their job while hating another part (like environment or relationships).
5. **Workload Stress Indicator (`0–100`, current mean `38.7`):** Blends `OverTime` (`60%` weight) and `BusinessTravel` frequency (`40%` weight) into 6 levels (`0, 20, 40, 60, 80, 100`).

### Why This Project Matters (The Key Discovery)
Our data uncovered a counter-intuitive trap: employees in the **High Burnout Risk** group (`n = 126`) actually have a **higher Engagement Index (`60.1`)** than Low-Risk staff (`56.7`), yet **1 in 3 (`33.3%`) left**, compared with just **`9.1%`** in Low Risk! Dedicated overtime workers keep pushing hard until exhaustion hits—so looking at engagement scores without burnout and workload indicators creates a dangerous blind spot.

---

## 3. Technical Architecture & Data Flow

```mermaid
flowchart LR
    A["Palo Alto Networks.csv<br/>(1,470 rows, 31 cols)"] --> B["src/data_loader.py<br/>Schema Check, Imputation,<br/>0-100 & Z-Score Normalization"]
    B --> C["src/metrics.py<br/>5 KPIs, Burnout Tiers,<br/>Stagnation Flags, SciPy Tests"]
    C --> D["src/charts.py &<br/>src/dashboard_sections.py<br/>Plotly Visuals + Triage Tables"]
    D --> E["app.py<br/>Streamlit Sidebar Filters<br/>& 5 Diagnostic Modules"]
    C --> F["scripts/generate_analysis_artifacts.py<br/>Verified JSON + Static PNG Charts"]
```

- **Why Python + Pandas + SciPy?** Industry-standard data manipulation (`pandas`), exact mathematical arrays (`numpy`), and statistical validation (`scipy.stats.mannwhitneyu`, `chi2_contingency`).
- **Why Plotly + Streamlit?** Interactive hover tooltips, dynamic threshold lines, cascading sidebar filters (`@st.cache_data`), and fast web delivery with zero custom JavaScript frontend overhead.

---

## 4. My Actual Role in AI-Assisted Development

*Honest disclosure per `ai-project-director` identity guidelines:*
- I directed the architecture, client requirement alignment, and analytical verification using AI coding tools rather than manually writing every line of boilerplate code.
- **My decisions & oversight:** Translating the client brief into bounded `[0, 100]` KPI formulas (`Burnout Risk`, `Satisfaction Stability`, `Workload Stress`), validating outputs directly against `Palo Alto Networks.csv`, catching data provenance caveats (benchmark role taxonomy, restricted `PerformanceRating` `3–4`, absent PII), reviewing automated `pytest` + `AppTest` + `ruff` results, and auditing every document so zero fabricated metrics appear.

---

## 5. Verified Features & Honest Limitations

### Verified Features (`IMPLEMENTED`)
- Step 1 CSV validation, ordinal `[1, 4]` bounds enforcement, missing-value median imputation guard, `0–100` + Z-score normalization.
- All 5 diagnostic KPIs and `Low` / `Medium` / `High` burnout risk stratification.
- Explicit Workload & Stress comparisons across OverTime (`Yes` vs. `No`), the 6-tier `Workload Stress Indicator` gradient (`0–100`), `BusinessTravel`, and `DistanceFromHome`.
- Career-stage & stagnation diagnostics (`JobLevel`, `YearsAtCompany`, `YearsInCurrentRole`, `YearsSinceLastPromotion`, `Career_Stagnation_Flag`) plus secondary context visuals (`YearsWithCurrManager`, `TrainingTimesLastYear`, `StockOptionLevel`, `MonthlyIncome` quartiles, `Gender`, `PerformanceRating`, `Education`).
- Manager Action Panel priority hotspot bar chart, primary dissatisfaction gap breakdown chart, and de-identified `P1`/`P2`/`P3` CSV action export (sanitized against `CWE-1236` formula injection including `\n` and whitespace-prefixed formulas).
- Contextual `Stayed vs. Left` validation with live core, secondary, and **per-dimension Mann-Whitney U (`Rank_Biserial_r`)** and Chi-Square tests.
- Interactive Streamlit app with Department/JobRole cascading filters, OverTime radio toggle, Engagement threshold slider, Tenure range slider, Reset button, `10 MB` CSV upload limit, and zero Streamlit deprecation warnings.

### Honest Limitations (`VERIFIED` Constraints)
- **Dataset Provenance:** `Palo Alto Networks.csv` contains `1,470` records and `31` attributes matching a generalized HR benchmark schema (e.g., `Laboratory Technician`, `Healthcare Representative`), not live cybersecurity SOC telemetry; `PerformanceRating` only contains `3` and `4`.
- **Cross-Sectional Snapshot:** Captures one time slice without quarterly longitudinal survey waves or qualitative text feedback.
- **No Predictive Profiling:** Alert tiers (`P1`/`P2`/`P3`) are rule-based preventive triage indicators, not ML attrition predictions.

---

## 6. Industry Research & Benchmarks

- **WHO ICD-11 (`QD85`):** Officially defines burn-out as chronic workplace stress not successfully managed ([WHO](https://www.who.int/news/item/28-05-2019-burn-out-an-occupational-phenomenon-international-classification-of-diseases)).
- **U.S. Surgeon General Workplace Mental Health Framework:** Anchors policy on *Work-Life Harmony*, *Protection from Harm*, *Connection*, *Mattering*, and *Growth* ([HHS](https://www.hhs.gov/surgeongeneral/reports-and-publications/workplace-well-being/index.html)).
- **CDC / NIOSH *Total Worker Health®*:** Links overtime and irregular work schedules directly to fatigue and occupational safety ([CDC/NIOSH](https://www.cdc.gov/niosh/twh/)).
- **Gallup State of the Global Workplace (2026 Edition):** Reports `20%` global employee engagement in 2025 (`$10 trillion` lost productivity) and `40%` global daily workplace stress (`50%` in the U.S. and Canada) ([Gallup](https://www.gallup.com/workplace/349484/state-of-the-global-workplace.aspx)).
- **ISC2 & Gartner Context:** ISC2's 2026 study reports `77%` of cybersecurity professionals experience moderate-to-high workplace stress ([ISC2](https://www.isc2.org/Insights/2026/12/2026-ISC2-Cybersecurity-Workforce-Study)); Gartner Peer Community's survey (`n = 144` leaders) finds `56%` report cybersecurity employee burnout in the past 12 months (`50%` of `n = 80` saw burnout-related quitting and `73%` learned via observation vs. `21%` self-disclosure) ([Gartner PDF](https://peer-community.static.gartner.com/omirs/cybersecurity-employee-burnout-causes-prevention-strategies-uav.pdf)); SHRM benchmarks salaried turnover replacement at `6–9 months` of annual pay ([SHRM](https://conference.shrm.org/linkage-institute/roi-calculator)).

---

## 7. Submission Requirement Checklist (Client + Unified Mentor Check)

| Deliverable / Requirement | Status | Evidence | Remaining User Action |
|---|---|---|---|
| Analytical Methodology (Steps 1–6) & 5 KPIs | `IMPLEMENTED & TESTED` | `src/data_loader.py` (`11/11` pass), `src/metrics.py` (`10/10` pass), `src/charts.py` (`11/11` incl. WCAG 2.2 AA contrast pass) | None |
| Streamlit Live Analytics Dashboard (4 Modules + Audit Tab + Sub-Views + Filters) | `IMPLEMENTED & TESTED` | `app.py`, `src/dashboard_sections.py`, `tests/test_app_smoke.py` (`5/5` pass), `ruff` `All checks passed!`, `scripts/verify_live_browser.py` (`Exit 0`, desktop `1440×960` + mobile `390×844`, `0` console/JS/HTTP errors, custom KPI cards, `st.segmented_control` sub-views, `st.column_config` tables), `.github/workflows/ci.yml` (`b0c0975` run `53117242852` passed), Live URL: https://palo-alto-networks-f2nhhdwf3vgiqqqgbfugxz.streamlit.app/ (`HTTP 200`, rendered UI verified) | Monitor Pillow `> 13.0.0` for `CVE-2026-137940` |
| Research Paper (EDA, insights, recommendations) | `IMPLEMENTED` | `docs/RESEARCH_PAPER.md` + `assets/charts/*.png` + regenerated `assets/verified_metrics_summary.json` | Export to PDF/DOCX if portal requires file upload |
| Executive Summary for Government Stakeholders | `IMPLEMENTED` | `docs/EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md` | Review & export if PDF required |
| Professional GitHub `README.md` | `IMPLEMENTED` | `README.md` (updated for Phases 1–5 UX/UI redesign, `37 passed` & link/anchor-verified) | Push latest UX/UI commit to `origin/main` |
| Part A Demo Video + Part B Feedback Video (Unified Mentor) | `READY TO RECORD` | Timed script & cue cards below | Record Part A screen+cam demo & genuine Part B reflection video |

---

## 8. Video Presentation Strategy (`07:00` Format)

- **Audience:** Hiring reviewers, corporate HR/tech leaders, Unified Mentor evaluators, and non-technical stakeholders.
- **Format:** Picture-in-Picture (On-camera intro/outro + Live Streamlit Screen Recording).
- **Story Arc:** *Reactive attrition fails -> Early-warning 5-KPI framework -> Live app walkthrough -> Surprising "Engaged Overwork" insight -> Actionable Manager Panel -> Honest limitations & close.*

| Chapter | Time | Duration | Mode | Core Message |
|---|---:|---:|---|---|
| 1. Hook & Business Problem | `00:00–01:00` | `60s` | Camera + Title Slide/App Hero | Shift from post-exit attrition tracking to early burnout detection |
| 2. Dataset & 5-KPI Architecture | `01:00–02:10` | `70s` | Screen (`README.md` Mermaid + Top KPI Banner) | Explain `1,470` records, data validation, and 5 intuitive KPIs |
| 3. Live Demo: Engagement & Burnout Paradox | `02:10–03:55` | `105s` | Screen (Tab 1 & Tab 2 + OverTime Toggle) | Show why `60.1` Engagement in High Burnout still yields `33.3%` attrition |
| 4. Live Demo: Roles, Career Stage & Action Panel | `03:55–05:30` | `95s` | Screen (Tab 3 & Tab 4 + Threshold Slider) | Demo Research Scientists, Stagnation, P1/P2/P3 Alerts & CSV export |
| 5. Validation, Ethics & AI-Assisted Process | `05:30–06:30` | `60s` | Screen (Tab 5 + `docs/` glimpse) | Show Mann-Whitney/Chi-Square proof, zero PII, honest limitations |
| 6. Business Value & Closing | `06:30–07:00` | `30s` | On-Camera Full Screen | Summarize preventive retention impact and thank viewers |

---

## 9. Complete Timed Spoken Script (`07:00` | ~115–125 WPM)

### Chapter 1 — Opening & Business Problem (`00:00–01:00`)
- **VISUAL:** On-camera intro transitioning at `00:25` to browser showing `http://localhost:8501` hero banner.
- **ACTION:** Smile into camera; switch to screen share showing top dashboard KPI strip.
- **SPOKEN SCRIPT:**
  > "Hi everyone. In high-pressure organizations like cybersecurity leader Palo Alto Networks, losing experienced talent rarely starts the day an employee submits a resignation letter. It builds quietly over months of overtime, poor work-life balance, and declining satisfaction. Most HR dashboards only count attrition after people leave. That is too late. So for this project, I directed and built a preventive Employee Engagement, Satisfaction, and Burnout Diagnostic System using Python, SciPy, Plotly, and Streamlit. Over the next few minutes, I will walk you through the data pipeline, the five diagnostic KPIs, and a surprising pattern we uncovered inside the workforce data."
- **TRANSITION:** "Let's start with what data powers this tool and how those five KPIs work."
- **PRESENTATION TIP:** Pause 1 second after "That is too late" for emphasis.

### Chapter 2 — Dataset, Architecture & Five KPIs (`01:00–02:10`)
- **VISUAL:** Top KPI Banner in Streamlit (`57.4 / 100`, `34.8 / 100`, `2.76 / 4.0`, `45.3 / 100`, `38.7 / 100`) and quick glance at Mermaid diagram in `README.md`.
- **ACTION:** Hover cursor across each of the 5 metric cards from left to right.
- **SPOKEN SCRIPT:**
  > "The diagnostic engine analyzes 1,470 employee records across 31 workforce attributes—with zero missing values and zero duplicates verified automatically on load. We combined four one-to-four survey scales—Job Involvement, Job, Environment, and Relationship Satisfaction—into a normalized Engagement Index averaging 57.4 out of 100. Next to it, our Burnout Risk Score tracks overtime paired with low Work-Life Balance. Third is the Work-Life Balance Index at 2.76 out of 4. Fourth is Satisfaction Stability at 45.3—which catches employees who love their core role but feel frustrated by their environment or relationships. And fifth is our Workload Stress Indicator combining overtime and business travel."
- **TRANSITION:** "Now let's jump into the live dashboard to see what these metrics actually reveal."
- **PRESENTATION TIP:** Keep cursor movements slow and deliberate as you name each KPI.

### Chapter 3 — Live Demo: Engagement Health & The Burnout Paradox (`02:10–03:55`)
- **VISUAL:** Tab 1 (`Engagement Health Overview`), then click Tab 2 (`Burnout Risk Dashboard`), then toggle Sidebar `Overtime Filter`.
- **ACTION:** Point to the Stacked Bar Chart in Tab 1, then switch to Tab 2, highlight the `OverTime = Yes, WLB = 1` cell (`45.5%`) and scroll briefly to the `OverTime vs. Non-Overtime` and `Workload Stress Gradient (0–100)` charts.
- **SPOKEN SCRIPT:**
  > "Inside Module 1, notice that while overall engagement averages 57.4, nearly 39 percent of employees give low ratings of 1 or 2 on Job, Environment, or Relationship Satisfaction. That creates uneven stability. Now watch what happens when I click Module 2, the Burnout Risk Dashboard. Out of 1,470 employees, 126—about 8.6 percent—sit in High Burnout Risk because they work overtime AND report poor work-life balance of 2 or less. Here is our centerpiece finding: high-burnout employees actually score 60.1 on Engagement, slightly higher than low-risk staff at 56.7. Yet their historical attrition jumps to 33.3 percent—and spikes to 45.5 percent where balance hits 1—compared with just 9.1 percent in low risk. Right below, our Workload Stress Gradient climbs nearly tenfold from 4.3 percent attrition at zero stress up to 41.9 percent when overtime combines with frequent travel."
- **TRANSITION:** "So which roles, career stages, and manager transitions carry the highest strain? Let's check Module 3."
- **PRESENTATION TIP:** Slow down slightly on `60.1`, `33.3%`, `9.1%`, and `41.9%`—these are your strongest empirical anchors.

### Chapter 4 — Live Demo: Roles, Career Stage & Manager Action Panel (`03:55–05:30`)
- **VISUAL:** Tab 3 (`Role & Career Stage Analysis`) followed by Tab 4 (`Manager Action Panel`) + Sidebar sliders.
- **ACTION:** Point to `Research Scientist` bubble and `Promotion Lag` / `Manager Tenure` charts in Tab 3; switch to Tab 4, point to the `Intervention Priority` and `Primary Dissatisfaction Gap` charts, drag `Engagement Alert Threshold` from `45` to `50`, filter `Department` to `Sales`, then click `Reset Filters`.
- **SPOKEN SCRIPT:**
  > "In Module 3, clear hotspots emerge. Research Scientists carry the highest overtime at 33.2 percent and High-Burnout share at 11 percent. Research Directors have the lowest Engagement at 55.5 and 35 percent stagnation despite low departures—silent disengagement. Two context patterns stand out: five-plus years without promotion coincides with 43.3 Satisfaction Stability—not statistically significant overall at p=0.11—and year-zero manager transitions show 32.3 percent attrition versus 11 percent at six-plus years, partly reflecting lower-paid newer hires. In Module 4, the Manager Action Panel highlights priority segments and dissatisfaction drivers. Watch as I raise the Engagement Threshold slider or filter to Sales: P1 Critical alerts, priority charts, and the de-identified CSV action roster update instantly."
- **TRANSITION:** "Before wrapping up, let's check statistical validation and ethical boundaries in Module 5."
- **PRESENTATION TIP:** Wait 2 seconds after adjusting the slider so the audience sees the charts and numbers refresh.

### Chapter 5 — Validation, Ethics & AI-Assisted Workflow (`05:30–06:30`)
- **VISUAL:** Tab 5 (`Contextual Attrition & Data Audit`), scrolling briefly to the Mann-Whitney and Chi-Square table.
- **ACTION:** Highlight `p = 5.84e-10` and `p = 2.56e-15`, then show Data Validation summary (`0` missing, `0` duplicates).
- **SPOKEN SCRIPT:**
  > "In Module 5, we validate our framework strictly as historical context. Departed employees scored over 8 points lower on Engagement and worked more than double the overtime—confirmed with highly significant Mann-Whitney U and Chi-Square tests. Just as importantly, I built clear governance guardrails: zero personally identifiable information is stored, every record uses a synthetic ID like PAN-0001, and alerts trigger supportive workload checks rather than punishment. I also document honest limits in our reports—specifically benchmark role labels and cross-sectional survey scope. Using AI-assisted workflows, I designed the KPI rules, ran unit and Streamlit tests, and verified every figure against the CSV."
- **TRANSITION:** "Let's wrap up with the business impact of this system."
- **PRESENTATION TIP:** Keep tone candid and grounded when explaining data provenance and AI-assisted role.

### Chapter 6 — Closing & Business Impact (`06:30–07:00`)
- **VISUAL:** Return to full-screen camera (or subtle view of Dashboard Hero Banner).
- **ACTION:** Maintain confident eye contact.
- **SPOKEN SCRIPT:**
  > "Together, the live Streamlit dashboard, the technical Research Paper, and the Government Stakeholder Brief turn static HR spreadsheets into an actionable early-warning radar. By tracking burnout, satisfaction stability, and workload stress together, leadership can intervene months before burnout turns into attrition. Thank you for watching—I look forward to your questions."
- **PRESENTATION TIP:** Hold a calm smile for 2 seconds before ending the recording.

---

## 10. Timing Audit (`100–130 WPM` Target)

| Chapter | Spoken Words (Body + Transition) | Est. Speak Time (@120 WPM) | Navigation / Demo Buffer | Planned Slot |
|---|---:|---:|---:|---:|
| 1. Opening | `114` words (`100 + 14`) | `~57s` | `3s` | `00:00–01:00` (`60s`) |
| 2. Data & 5 KPIs | `114` words (`100 + 14`) | `~57s` | `13s` | `01:00–02:10` (`70s`) |
| 3. Burnout & Stress Paradox | `153` words (`137 + 16`) | `~77s` | `28s` | `02:10–03:55` (`105s`) |
| 4. Career, Context & Action Panel | `125` words (`112 + 13`) | `~63s` | `32s` | `03:55–05:30` (`95s`) |
| 5. Validation & AI Process | `111` words (`101 + 10`) | `~56s` | `4s` | `05:30–06:30` (`60s`) |
| 6. Closing | `50` words | `~25s` | `5s` | `06:30–07:00` (`30s`) |
| **Total** | **`667` words (`600` body + `67` transitions)** | **`~5m 34s`** | **`~1m 26s`** | **`07:00` (`420s`)** |

---

## 11. Screen Recording Plan (What to Show / Avoid)

- **Show:** `http://localhost:8501` at `1280×800` or `1440×900` dark theme, all 5 KPI cards, Stacked Dimensions chart, Burnout Heatmap (`45.5%` cell), `OverTime vs. Non-Overtime` and `Workload Stress Gradient (0–100)` charts, `Promotion Lag` & `Manager Tenure` charts, `Manager Action Panel` priority hotspot + gap charts & slider interaction, Contextual Statistical Test p-values, and clean file links to `docs/RESEARCH_PAPER.md` and `docs/EXECUTIVE_SUMMARY_GOVERNMENT_STAKEHOLDERS.md`.
- **Avoid:** Terminal pip logs, `.venv` directories, raw `verified_metrics_summary.json` wall of text, desktop notifications, unrelated browser tabs.
- **Backup Plan:** If Streamlit fails to load live during recording, keep the pre-generated static charts in `assets/charts/` (`01`–`06`) and verified screenshots in `assets/screenshots/` open alongside `pytest` test output and `docs/RESEARCH_PAPER.md`.

---

## 12. Q&A Preparation

1. **Why not just build an attrition prediction ML model?**  
   *Answer:* The client explicitly requested preventive employee experience diagnostics rather than reactive churn prediction. Rule-based KPIs (`Burnout Risk`, `Stability`, `Workload Stress`) are 100% transparent, auditable for government/HR stakeholders, and tell managers *why* a team is strained—not just a black-box probability.
2. **Why is Engagement higher (`60.1`) in the High Burnout tier than Low Risk (`56.7`)?**  
   *Answer:* Overtime staff (`n = 416`) record a higher composite `Engagement Index` (`59.48` vs. `56.63` for non-overtime staff, verified in `assets/verified_metrics_summary.json` -> `overtime_split`), pulling the High Burnout tier mean up—specifically driven by higher `EnvironmentSatisfaction` (`2.84` vs. `2.67`), `RelationshipSatisfaction` (`2.80` vs. `2.68`), and `JobSatisfaction` (`2.77` vs. `2.71`), while `JobInvolvement` is flat (`2.73` vs. `2.73`) and `WorkLifeBalance` dips slightly (`2.73` vs. `2.77`; verified in `overtime_dimension_means`). Yet when `WorkLifeBalance <= 2`, `33.3%` still leave—dedicated performers burn out quietly unless balance and overtime are monitored alongside engagement.
3. **How is Satisfaction Stability Score calculated?**  
   *Answer:* Using population standard deviation (`ddof=0`) across the four `1–4` engagement dimensions divided by `1.5` (the mathematical maximum `pstdev` of four `[1, 4]` ratings: `1, 1, 4, 4`), subtracted from `1` and scaled `0–100`.
4. **Is this live Palo Alto Networks employee data?**  
   *Answer:* It uses the `Palo Alto Networks.csv` dataset provided in the project brief (`1,470` rows, `31` columns). Because job roles include `Laboratory Technician` and `Healthcare Representative`, we explicitly disclose in our Audit Report and Research Paper that it reflects a standard benchmark HR schema adapted for the Palo Alto Networks diagnostic case study.
5. **What if a real HR CSV export has missing survey responses?**  
   *Answer:* `src/data_loader.py` validates schemas, clips out-of-range ordinals to `[1, 4]`, imputes missing satisfaction ratings with the column median, and tags `Imputed_Satisfaction_Flag = True` for audit transparency.
6. **Which individual engagement dimensions differ significantly between Stayed and Left, and what about the `pip-audit` advisory?**  
   *Answer:* In Tab 5 (`dimension_statistical_tests`), `JobInvolvement` (`p = 4.65e-06`), `JobSatisfaction` (`p = 7.96e-05`), `EnvironmentSatisfaction` (`p = 2.17e-04`), and `WorkLifeBalance` (`p = 4.65e-02`) are statistically significant, whereas `RelationshipSatisfaction` is **not** (`p = 0.102`). On security, `pip-audit` flags `1` unpatched transitive `MODERATE` CVE (`pillow 13.0.0`, `CVE-2026-137940` in `PIL.ImageMath`), with zero `ImageMath` reachability in our CSV-only app, `streamlit`, or `matplotlib`; it carries a documented scoped waiver until Pillow `> 13.0.0` ships on PyPI.

---

## 13. Rehearsal Cue Cards

- **Card 1 (Intro):** Reactive attrition = too late -> Preventive early-warning radar -> 5 KPIs on `1,470` records.
- **Card 2 (KPIs):** Engagement `57.4` | Burnout `34.8` (`8.6%` High Risk) | WLB `2.76` | Stability `45.3` | Stress `38.7`.
- **Card 3 (Centerpiece Insight):** High Burnout Eng = `60.1`, Attrition = `33.3%` (`45.5%` at `WLB=1`) vs Low Risk `9.1%`! Workload Stress `0 -> 100` climbs `4.3% -> 41.9%`!
- **Card 4 (Hotspots, Context & Action):** Research Scientists (`11.0%` burnout) | Research Directors (`55.5` eng, silent) | Promo Lag `5+y` (`43.3` stability) | New Mgr `0y` (`32.3%` attr) | Threshold slider + hotspot charts + CSV export.
- **Card 5 (Validation & Integrity):** `p = 5.84e-10` (`RelationshipSat` NS at `p = 0.102`) | Zero PII (`PAN-0001`) | Benchmark schema caveat | `37/37 pytest` + `ruff` + WCAG 2.2 AA + live Chrome desktop/mobile pass (`1` waived transitive Pillow CVE).

---

## 14. Final Recording Checklist

- [ ] Close Slack/Teams/email notifications; enable Do Not Disturb.
- [ ] Run `.\.venv\Scripts\python.exe -m streamlit run app.py` and verify `http://localhost:8501` loads cleanly at 100% browser zoom (`1440×900`).
- [ ] Reset sidebar filters before hitting Record.
- [ ] Test microphone levels (`-12 dB` to `-6 dB` peak) and front lighting.
- [ ] Keep Cue Cards visible near webcam eye line; record one full dry run checking `07:00` pacing.
- [ ] For Unified Mentor **Part B Feedback Video**, record separately in your own natural voice speaking only about your genuine personal learning and experience.
