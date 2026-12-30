# Preventive Employee Engagement, Satisfaction, and Burnout Diagnostic Analysis at Palo Alto Networks

**Document Type:** Analytical Research Paper (Deliverable 1)  
**Source Dataset:** `Palo Alto Networks.csv` (`n = 1,470` employee records, `31` attributes)  
**Analytical Focus:** Preventive Employee Experience Diagnostics (Non-Predictive Triage)

---

## Abstract

In high-pressure technology and cybersecurity enterprises, workforce attrition is frequently the visible final stage of unaddressed occupational burnout, schedule overload, and localized dissatisfaction. Using the client-supplied workforce dataset (`Palo Alto Networks.csv`, `n = 1,470`), this study operationalizes a six-stage diagnostic methodology and five quantitative Key Performance Indicators (KPIs): the **Engagement Index** (`0–100`), **Burnout Risk Score** (`0–100`), **Work-Life Balance Index** (`1–4`), **Satisfaction Stability Score** (`0–100`), and **Workload Stress Indicator** (`0–100`).

Empirical findings challenge conventional HR intuition. While employees who departed exhibited significantly lower composite engagement (`50.42` vs. `58.79`, Mann-Whitney `U = 182,951.0, p = 5.84e-10`) and substantially higher overtime prevalence (`53.59%` vs. `23.44%`), **high engagement did not insulate overtime workers from burnout-linked turnover**. Employees classified in the **High Burnout Risk** tier (`OverTime = Yes` and `WorkLifeBalance <= 2`, `n = 126`, `8.57%`) recorded the highest mean Engagement Index (`60.12`) alongside a **`33.33%` contextual attrition rate**—more than **3.6×** the `9.13%` rate in the Low Burnout cohort (`n = 756`). Across the **Workload Stress Indicator**, contextual attrition rose nearly tenfold from **`4.35%`** at minimum stress (`0.0`, no overtime + non-travel) to **`41.86%`** at maximum stress (`100.0`, overtime + frequent travel). These findings validate shifting HR interventions from reactive exit analysis to multi-dimensional early-warning diagnostics.

---

## 1. Background, Problem Context & Dataset Provenance

### 1.1 Organizational Context
High-performance security organizations operate under continuous operational tempo, incident-response obligations, and rapid product cycles. Consistent with World Health Organization (WHO) ICD-11 guidance classifying burn-out (`QD85`) as an occupational phenomenon arising from *"chronic workplace stress that has not been successfully managed"* ([WHO, 2019](https://www.who.int/news/item/28-05-2019-burn-out-an-occupational-phenomenon-international-classification-of-diseases)), reactive retention programs triggered after resignation notices fail to prevent productivity erosion or knowledge loss.

External industry benchmarks underscore the scale of this risk:
- **ISC2 Cybersecurity Workforce Study:** Reports that `77%` of cybersecurity professionals experience moderate-to-high workplace stress, with `36%` of stressed respondents identifying keeping up with new and emerging technologies as the primary driver and `44%` reporting high stress at organizations experiencing staff shortages vs. `26%` at properly staffed teams ([ISC2](https://www.isc2.org/Insights/2026/12/2026-ISC2-Cybersecurity-Workforce-Study)).
- **Gartner Cybersecurity Burnout Research:** In a Gartner Peer Community survey of `144` information security and IT leaders, `56%` reported that one or more of their cybersecurity employees experienced burnout in the past 12 months (with another `44%` warning one or more may be at risk); among leaders managing burned-out staff (`n = 80`), `54%` cited unrealistic expectations, `50%` cited pressure to work late nights and/or weekends, `73%` noticed burnout via observation vs. only `21%` employee self-disclosure, and `50%` saw affected employees subsequently quit ([Gartner PDF](https://peer-community.static.gartner.com/omirs/cybersecurity-employee-burnout-causes-prevention-strategies-uav.pdf)).
- **Gallup Global Engagement Benchmark:** The 2026 edition of Gallup's *State of the Global Workplace* reports that global employee engagement fell to `20%` in 2025 (its lowest level since 2020, costing an estimated `$10 trillion` in lost productivity), while `40%` of workers globally (`50%` in the U.S. and Canada) report experiencing substantial daily stress ([Gallup](https://www.gallup.com/workplace/349484/state-of-the-global-workplace.aspx)).
- **Turnover Cost Benchmark:** Society for Human Resource Management (SHRM) benchmarks commonly estimate salaried employee replacement at `6 to 9 months` (`50%–75%`) of annual salary when accounting for recruitment, onboarding, and productivity ramp-up ([SHRM](https://conference.shrm.org/linkage-institute/roi-calculator)).

### 1.2 Data Provenance & Scope Disclosure (Verification Standard)
Inspection of `Palo Alto Networks.csv` verifies **1,470 rows**, **31 columns**, **0 missing values**, and **0 duplicate rows**. All ordinal scales (`1–4`, `1–5`, `0–3`) conform to expected ranges, with two important provenance observations documented for analytical rigor:
1. **Benchmark Schema Adaptation:** Role labels (`Laboratory Technician`, `Healthcare Representative`, `Manufacturing Director`) and overall feature distributions reflect a generalized 1,470-record HR benchmark structure adapted for the Palo Alto Networks diagnostic case study rather than live SOC/engineering telemetry logs. Policy and tactical takeaways should therefore be calibrated against internal HRIS surveys prior to production rollout.
2. **Restricted `PerformanceRating` Range & Absent PII:** `PerformanceRating` contains only ratings `3` (`84.6%`) and `4` (`15.4%`) with zero scores of `1` or `2`. No personal identifiers or `EmployeeNumber` columns exist; deterministic anonymized identifiers (`PAN-0001` through `PAN-1470`) are generated solely for operational triage.

---

## 2. Analytical Methodology & KPI Definitions

The analytical pipeline implemented in [src/data_loader.py](../src/data_loader.py) and [src/metrics.py](../src/metrics.py) executes six deterministic steps:

### Step 1: Data Validation & Normalization
- **Scale & Categorical Verification:** All `1–4` scales (`JobInvolvement`, `JobSatisfaction`, `EnvironmentSatisfaction`, `RelationshipSatisfaction`, `WorkLifeBalance`, `PerformanceRating`), `1–5` scales (`Education`, `JobLevel`), `0–3` (`StockOptionLevel`), `Attrition` (`{0, 1}`, with case-insensitive `"Yes"`/`"No"` mapping for IBM-format uploads), `OverTime` (`Yes`/`No`), and `BusinessTravel` (`Non-Travel`, `Travel_Rarely`, `Travel_Frequently`) are validated against schema contracts. Non-negative numeric columns (including `TrainingTimesLastYear`), `inf`/`-inf` values, fractional ordinal rounding, cross-column tenure consistency, and duplicate `Employee_ID` entries are explicitly checked with audit warnings.
- **Missing Value Protocol:** Although `Palo Alto Networks.csv` has `0` missing values, the pipeline supports real-world incomplete survey exports via median ordinal imputation with an explicit boolean audit flag (`Imputed_Satisfaction_Flag`).
- **Dual Normalization:** Each `1–4` score $x$ is min-max scaled onto $[0, 100]$ via:
  $$x_{\text{norm}} = \frac{x - 1}{3} \times 100$$
  alongside Z-score standardization $z = \frac{x - \mu}{\sigma}$ for cross-dimension statistical comparison.

### Step 2–5: Five Quantitative KPI Formulations

| KPI | Mathematical Formulation | Range | Diagnostic Purpose |
|---|---|---|---|
| **Engagement Index** | $\frac{1}{4}\sum_{d \in \{JI, JS, ES, RS\}} \frac{d - 1}{3} \times 100$ | `0–100` | Unified composite engagement health (also tracked on raw `1–4` and Z-score scales). |
| **Burnout Risk Score** | $50 \cdot \mathbb{I}(\text{OverTime}=\text{Yes}) + 50 \cdot \left(\frac{4 - \text{WLB}}{3}\right)$ | `0–100` | Direct indicator combining overtime strain (`50 pts`) and work-life deficit (`50 pts`). Aligns monotonically with **Low** (`No OT, WLB>=3`), **Medium** (`XOR`), and **High** (`OT=Yes & WLB<=2`) tiers. |
| **Work-Life Balance Index** | $\overline{\text{WorkLifeBalance}}$ (and $\frac{\text{WLB}-1}{3}\times 100$) | `1–4` (`0–100`) | Evaluates recovery and boundary sustainability across teams. |
| **Satisfaction Stability Score** | $\left(1 - \frac{\sigma_{\text{pop}}(JI, JS, ES, RS)}{1.5}\right) \times 100$ | `0–100` | Measures cross-dimension consistency (`1.5` = theoretical max `pstdev` of four scores in `[1,4]`). Low scores pinpoint localized friction (e.g., high `JobSatisfaction` + poor `EnvironmentSatisfaction`). |
| **Workload Stress Indicator** | $\big(0.60\cdot\mathbb{I}(\text{OverTime}=\text{Yes}) + 0.40\cdot w_{\text{travel}}\big)\times 100$ | `0–100` | Captures structural load across `OverTime` (`60%`) and `BusinessTravel` (`Non-Travel=0.0`, `Rarely=0.5`, `Frequently=1.0`; `40%`), yielding 6 discrete stress tiers (`0, 20, 40, 60, 80, 100`). |

### Step 6: Contextual Attrition Validation (Non-Predictive)
Attrition is retained strictly as an ex-post empirical benchmark to verify whether early-warning KPIs distinguish historical departures from retained cohorts without training black-box churn predictors.

---

## 3. Exploratory Data Analysis & Verified Results

### 3.1 Organization-Wide Baseline KPIs (`n = 1,470`)
- **Engagement Index:** `57.44 / 100` (raw composite mean `2.72 / 4.00`)
- **Burnout Risk Score:** `34.80 / 100` (`126` High Risk = `8.57%`; `588` Medium Risk = `40.00%`; `756` Low Risk = `51.43%`)
- **Work-Life Balance Index:** `2.76 / 4.00` (`58.71 / 100`)
- **Satisfaction Stability Score:** `45.25 / 100` (revealing substantial within-employee score divergence across domains)
- **Workload Stress Indicator:** `38.71 / 100` (`28.30%` working overtime; `18.84%` frequent travel)
- **Below Alert Threshold (`< 45.0 / 100`):** `353` employees (`24.01%`)
- **Career Stagnation Flag (`YearsInCurrentRole >= 4` & `YearsSinceLastPromotion >= 3`):** `323` employees (`21.97%`)
- **Contextual Historical Attrition:** `237 / 1,470` (`16.12%`)

### 3.2 Dimensional Breakdown (`1–4` Ordinal Scales)

| Dimension | Mean (`1–4`) | Normalized (`0–100`) | Low Rating Share (`1` or `2`) | High Rating Share (`3` or `4`) |
|---|---:|---:|---:|---:|
| Job Involvement | `2.73` | `57.66` | `31.16%` | `68.84%` |
| Job Satisfaction | `2.73` | `57.62` | `38.71%` | `61.29%` |
| Environment Satisfaction | `2.72` | `57.39` | `38.84%` | `61.16%` |
| Relationship Satisfaction | `2.71` | `57.07` | `39.39%` | `60.61%` |
| Work-Life Balance | `2.76` | `58.71` | `28.84%` | `71.16%` |

Notably, nearly **4 in 10 employees** assign low scores (`1` or `2`) to `RelationshipSatisfaction` (`39.39%`), `EnvironmentSatisfaction` (`38.84%`), and `JobSatisfaction` (`38.71%`), even though overall averages hover near `2.72`. This explains why **Satisfaction Stability** averages only `45.25 / 100`: many employees remain engaged in their core work while experiencing acute friction in one specific workplace domain.

### 3.3 Burnout Risk Matrix & The "Engaged Overwork" Paradox

![Burnout Risk Matrix Heatmap](../assets/charts/01_burnout_matrix_heatmap.png)

![Burnout Tiers and Contextual Attrition](../assets/charts/04_burnout_tiers_and_attrition.png)

Cross-tabulating `OverTime` and `WorkLifeBalance <= 2` reveals a striking organizational paradox:

| Burnout Risk Tier | Headcount (%) | Engagement Index | Burnout Risk Score | Mean WLB | Contextual Attrition |
|---|---:|---:|---:|---:|---:|
| **Low** (`OverTime=No, WLB>=3`) | `756` (`51.43%`) | `56.67` | `14.09` | `3.15` | **`9.13%`** |
| **Medium** (Single Trigger) | `588` (`40.00%`) | `57.85` | `50.40` | `2.46` | **`21.43%`** |
| **High** (`OverTime=Yes, WLB<=2`) | `126` (`8.57%`) | **`60.12`** | `86.24` | `1.83` | **`33.33%`** |

Within the extreme intersection (`OverTime = Yes` & `WorkLifeBalance = 1`, `n = 22`), contextual attrition reaches **`45.45%`** despite a mean Engagement Index of `67.05`—compared with `8.45%` for `OverTime = No` & `WorkLifeBalance = 3` (`n = 639`). **Diagnostic insight:** Dedicated overtime contributors often appear superficially "engaged" in composite averages right up until chronic work-life depletion pushes them out. Note also a modest **`WLB = 4` paradox**: employees reporting `WLB = 4` show higher contextual attrition than `WLB = 3` in both non-overtime (`12.82%`, `n = 117` vs. `8.45%`, `n = 639`) and overtime cohorts (`33.33%`, `n = 36` vs. `28.74%`, `n = 254`), underscoring why single self-reported balance ratings cannot be interpreted in isolation from workload and career factors. Monitoring Engagement Index alone without pairing it with **Burnout Risk Score** and **Workload Stress** creates a dangerous blind spot.

### 3.4 Workload, Travel & Commute Stress Gradients

![Workload Stress Gradient and Commute Distance Impact](../assets/charts/05_workload_stress_and_commute.png)

- **Overtime Impact:** Overtime workers (`n = 416`, `28.30%`) exhibit `30.53%` contextual attrition vs. `10.44%` for non-overtime staff (`n = 1,054`; Chi-Square `87.56, p = 8.16e-21`).
- **Travel Frequency:** Contextual attrition escalates across travel cohorts: `Non-Travel` (`n = 150`, `8.00%`) → `Travel Rarely` (`n = 1,043`, `14.96%`) → `Travel Frequently` (`n = 277`, `24.91%`; Chi-Square `24.18, p = 5.61e-06`).
- **Workload Stress Indicator Gradient:** Across all 6 indicator levels (`0, 20, 40, 60, 80, 100`), contextual attrition climbs monotonically:
  `4.35%` (`0`, `n=115`) → `9.63%` (`20`, `n=748`) → `17.28%` (`40`, `n=191`) → `20.00%` (`60`, `n=35`) → `28.47%` (`80`, `n=295`) → **`41.86%`** (`100`, `n=86`).
- **Commute Distance (`DistanceFromHome`):** Mean `WorkLifeBalance` edges downward (`2.79` Short `0–5` → `2.75` Medium `6–15` → `2.72` Long `16+`), while contextual attrition climbs from `13.77%` (`Short`, `n=632`) to `16.11%` (`Medium`, `n=509`) and `20.67%` (`Long`, `n=329`), accompanied by `10.03%` High Burnout prevalence in long-commute staff.

### 3.5 Department, Role, Career-Stage & Secondary Context Dynamics

![Job Role Burnout Exposure](../assets/charts/03_jobrole_burnout_exposure.png)

![Promotion Lag Stability Erosion and Manager Tenure Risk](../assets/charts/06_career_stagnation_and_manager_tenure.png)

1. **Department Disparities:**
   - **Research & Development (`n = 961`)**: Lowest `WLB_Index` (`2.73`), highest `Burnout Risk Score` (`35.35`), and `8.84%` High Burnout share (`13.84%` attrition).
   - **Sales (`n = 446`)**: Lowest `Engagement Index` (`56.89`), highest `Workload Stress` (`38.88`), highest `Below Threshold` share (`26.46%`), highest `Stagnation` (`25.34%`), and highest contextual attrition (`20.63%`).
   - **Human Resources (`n = 63`)**: Highest `WLB_Index` (`2.92`) and lowest High Burnout (`3.17%`), yet elevated contextual attrition (`19.05%`) concentrated in non-managerial `Human Resources` (`n = 52`, `23.08%`).
2. **Role Hotspots:**
   - **Research Scientist (`n = 292`)**: Highest High Burnout Risk (`10.96%`), highest OverTime (`33.22%`), lowest `WorkLifeBalance` (`2.68`), and highest `Workload Stress` (`41.71`).
   - **Research Director (`n = 80`)**: Ranks **#1** in the composite Intervention Priority table (`22.8`), driven by the lowest Engagement Index (`55.52`), highest low-engagement share (`31.25% < 45.0`), low `EnvironmentSatisfaction` (`2.50`), and `35.00%` career stagnation yet only `2.50%` attrition—indicating **silent disengagement** among senior technical leaders.
   - **Sales Representative (`n = 83`)**: Low Engagement (`56.02`), high Workload Stress (`41.69`), and `39.76%` contextual attrition, heavily clustered at entry `JobLevel 1` (`26.34%` attrition across `n = 543`).
3. **Tenure & Career Stagnation:**
   - **Early-Career Vulnerability (`0–2 yrs` at company, `n = 342`):** Highest `High Burnout` (`10.23%`) among tenure bands, highest `Workload Stress` (`40.29`), and **`29.82%`** contextual attrition.
   - **Mid-Level Dip (`JobLevel 3`, `n = 218`) & Senior Burnout (`JobLevel 4`, `n = 106`):** `JobLevel 3` posts the lowest Engagement Index (`55.81`) alongside `40.37%` stagnation (`3–5 yrs` tenure drops to `56.84` Engagement), while `JobLevel 4` records the **highest High Burnout prevalence across seniority levels (`11.32%`)** alongside `31.13%` overtime and `48.11%` stagnation despite low attrition (`4.72%`, median income `$16,154`).
   - **Long-Tenured Stagnation (`5+ yrs` without promotion, `n = 260`) & The Stagnation Paradox:** Exhibits `90.38%` stagnation flag rate and the **lowest Satisfaction Stability Score (`43.29`)**. However, across the binary `Career_Stagnation_Flag` split, `Stagnant` employees (`n = 323`) actually exhibit *lower* contextual attrition (`13.00%` vs. `17.00%`), *lower* High Burnout (`7.12%` vs. `8.98%`), and substantially *higher* median income (`$7,654` vs. `$4,422`) than `Non-Stagnant` peers (`n = 1,147`), and the stability dip (`43.71` vs. `45.68`) is **not statistically significant at $\alpha = 0.05$** (`Mann-Whitney U = 195,945.5, p = 0.1095`).
4. **Manager Transitions, Training, Equity & Income Context:**
   - **New-Manager Transition Spike (`YearsWithCurrManager = 0`, `n = 263`):** Employees in year 0 with their current manager record the lowest Engagement Index (`55.96`), slightly lower `RelationshipSatisfaction` (`2.66` vs. `2.78` at `1–2 yrs`, `2.68` at `3–5 yrs`, `2.70` at `6+ yrs`) and lowest `JobInvolvement` (`2.61` vs. `2.75–2.77`), and **`32.32%`** contextual attrition vs. **`12.59%`** for `1+ yrs` (`n = 1,207`; `Chi-Square = 60.69, p = 6.69e-15`). **Confounding note:** year-0 manager tenure mixes true manager-change disruption with newly hired, lower-paid staff (`Median_Income = $2,979` vs. `$6,616` at `6+ yrs`, `n = 516`).
   - **Training Exposure (`TrainingTimesLastYear`):** Staff with `0` training sessions (`n = 54`) display `11.11%` High Burnout, `38.58` Burnout Risk Score, and `27.78%` contextual attrition, compared with `1.54%` High Burnout and `9.23%` attrition at `6` sessions (`n = 65`).
   - **Stock Options (U-Shape) & Income Context:** Employees with `StockOptionLevel = 0` (`n = 631`) record `24.41%` attrition vs. `9.89%` for `Level 1+` (`n = 839`; `Chi-Square = 55.03, p = 1.19e-13`), though the pattern is **U-shaped**: `Level 1` (`9.40%`, `n = 596`) and `Level 2` (`7.59%`, `n = 158`) hit the retention trough, while `Level 3` (`n = 85`, median income `$4,523`) rebounds to **`17.65%` attrition**, `10.59%` High Burnout, `34.12%` overtime, and the lowest Engagement (`55.88`). Across income quartiles, `Q1` (`n = 369`, median `$2,379`) shows `29.27%` attrition vs. `10.33%` in `Q4` (`n = 368`, median `$13,118`, which carries `41.85%` Career Stagnation).
   - **Workforce Equity & Performance Context:** `Female` employees (`n = 588`) report higher `OverTime` (`30.61%` vs. `26.76%`) and slightly lower Engagement (`56.68` vs. `57.95`) than `Male` colleagues (`n = 882`), **but lower contextual attrition (`14.80%` vs. `17.01%`), higher median income (`$5,081.5` vs. `$4,837.5`), and nearly identical Work-Life Balance (`2.76` vs. `2.76`)**. Top-rated `PerformanceRating = 4` staff (`n = 226`) score `55.79` Engagement vs. `57.74` for rating `3` (`n = 1,244`).

### 3.6 Contextual Validation: Stayed vs. Left

![Stayed vs Left Dimension Profile](../assets/charts/02_stayed_vs_left_dimensions.png)

| Comparison | Statistical Test | Group A | Group B | Test Statistic | p-value |
|---|---|---|---|---:|---:|
| Engagement Index: Stayed vs. Left | Mann-Whitney U | Stayed (`n=1,233`, mean `58.79`) | Left (`n=237`, mean `50.42`) | `182,951.0` | `5.84e-10` |
| Burnout Risk Score: Stayed vs. Left | Mann-Whitney U | Stayed (`n=1,233`, mean `32.04`) | Left (`n=237`, mean `49.16`) | `96,817.0` | `5.30e-18` |
| Burnout Risk Tier vs. Attrition | Chi-Square | Low / Medium / High | `n=1,470` | `67.20` | `2.56e-15` |
| OverTime vs. Attrition | Chi-Square | No (`n=1,054`) vs. Yes (`n=416`) | `n=1,470` | `87.56` | `8.16e-21` |
| Business Travel vs. Attrition | Chi-Square | 3 travel tiers | `n=1,470` | `24.18` | `5.61e-06` |

Composite **Engagement Index** (`58.79` vs. `50.42`, `p = 5.84e-10`) and **Burnout Risk Score** (`32.04` vs. `49.16`, `p = 5.30e-18`) differences between Stayed and Left cohorts are statistically significant, validating that these preventive indicators track real workforce risk. Verified per-dimension Mann-Whitney U tests (`dimension_statistical_tests` in `assets/verified_metrics_summary.json`):

| Dimension (1–4) | Stayed Mean | Left Mean | Mean Delta | Mann-Whitney U | Rank-Biserial `r` | p-value | Significant (`α = 0.05`) |
|---|---:|---:|---:|---:|---:|---:|---|
| Job Involvement | `2.77` | `2.52` | `+0.25` | `170,264.0` | `+0.165` | `4.65e-06` | Yes |
| Job Satisfaction | `2.78` | `2.47` | `+0.31` | `168,858.5` | `+0.156` | `7.96e-05` | Yes |
| Environment Satisfaction | `2.77` | `2.46` | `+0.31` | `167,434.0` | `+0.146` | `2.17e-04` | Yes |
| Relationship Satisfaction | `2.73` | `2.60` | `+0.13` | `155,542.5` | `+0.065` | `1.02e-01` | No |
| Work-Life Balance | `2.78` | `2.66` | `+0.12` | `156,511.5` | `+0.071` | `4.65e-02` | Yes |

---

## 4. Prioritized Recommendations for HR & Leadership

1. **P1 — Immediate Workload & Recovery Governance for High-Burnout Cohorts (`n = 126`, including `23` P1 Critical Alerts):**
   - Institute mandatory post-overtime recovery windows and workload rebalancing specifically targeting `Research Scientist` (`33.2%` overtime, `11.0%` high burnout), `Laboratory Technician` (`9.3%` high burnout), and `Sales Executive` (`8.9%` high burnout).
   - **Why:** Prevents high-involvement staff from crossing into acute exhaustion (`33.3%–45.5%` turnover zone).
2. **P2 — Dual-Stress Mitigation (Travel + Overtime Ceiling & Commute Flexibility):**
   - Monitor employees scoring `>= 80` on the **Workload Stress Indicator** (`n = 381`; contextual attrition `28.5%–41.9%`) and `Long Commute` staff (`16+` distance units, `n = 329`) for hybrid/remote scheduling accommodations and rotational travel caps.
3. **P2 — Early-Tenure, Manager-Transition & Training Guardrails (`0–2 yrs`, `YearsWithCurrManager = 0`):**
   - Address `29.8%` attrition in `0–2 yrs` tenure (`26.3%` in Level 1; `39.8%` in `Sales Representative`) and `32.3%` attrition during new-manager transitions (`YearsWithCurrManager = 0`) via structured 30/60/90/180-day workload reviews, manager transition coaching, and guaranteed annual training hours (protecting zero-training cohorts showing `11.1%` High Burnout).
4. **P3 — Targeted Career & Domain Pulse Interventions for Silent Disengagement:**
   - Deploy **Satisfaction Stability** diagnostics to intervene with `Research Director` (`31.3%` low engagement, `35.0%` stagnation) and `Manager` (`51.0%` stagnation) cohorts through technical dual-track growth paths, lateral rotation, and targeted environment/relationship listening sessions.

---

## 5. Limitations & Ethical Governance

- **Cross-Sectional Snapshot:** Data captures a single point in time; causal direction (whether poor environment preceded overtime or vice versa) requires longitudinal quarterly survey waves.
- **No Predictive Profiling:** Manager Action Panel alerts (`23` P1, `433` P2, `96` P3 at default threshold `45`) must strictly trigger supportive workload reviews and resource allocation—never punitive performance actions.
- **Survey Granularity:** Ordinal `1–4` scales lack free-text context and operational telemetry (e.g., pager/on-call hours, ticket backlog), which should be integrated in Phase 2 using privacy-preserving aggregated team metrics.

---

## 6. References & Authoritative Frameworks

1. World Health Organization (2019). *Burn-out an "occupational phenomenon": International Classification of Diseases (ICD-11, QD85)*. https://www.who.int/news/item/28-05-2019-burn-out-an-occupational-phenomenon-international-classification-of-diseases
2. U.S. Department of Health and Human Services — Office of the Surgeon General. *Framework for Workplace Mental Health and Well-Being*. https://www.hhs.gov/surgeongeneral/reports-and-publications/workplace-well-being/index.html
3. CDC / NIOSH. *Total Worker Health® Program*. https://www.cdc.gov/niosh/twh/
4. Gallup. *State of the Global Workplace Report Series*. https://www.gallup.com/workplace/349484/state-of-the-global-workplace.aspx
5. ISC2. *Cybersecurity Workforce Study*. https://www.isc2.org/Insights/2026/12/2026-ISC2-Cybersecurity-Workforce-Study
6. Gartner. *Cybersecurity Employee Burnout: Causes and Prevention Strategies*. https://peer-community.static.gartner.com/omirs/cybersecurity-employee-burnout-causes-prevention-strategies-uav.pdf
7. SHRM / Linkage Institute. *Turnover & Retention ROI Benchmarks*. https://conference.shrm.org/linkage-institute/roi-calculator
