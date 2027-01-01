"""Central configuration, schemas, scale definitions, and visual palettes."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATASET_PATH = PROJECT_ROOT / "Palo Alto Networks.csv"

# Core engagement & well-being ordinal columns (expected scale: 1 to 4)
ENGAGEMENT_DIMENSIONS = [
    "JobInvolvement",
    "JobSatisfaction",
    "EnvironmentSatisfaction",
    "RelationshipSatisfaction",
]

ORDINAL_1_TO_4_COLUMNS = [
    *ENGAGEMENT_DIMENSIONS,
    "WorkLifeBalance",
    "PerformanceRating",
]

SATISFACTION_AND_WLB_COLUMNS = [
    *ENGAGEMENT_DIMENSIONS,
    "WorkLifeBalance",
]

CATEGORICAL_TEXT_COLUMNS = [
    "Department",
    "JobRole",
    "EducationField",
    "Gender",
    "MaritalStatus",
]

ORDINAL_RANGES: dict[str, tuple[int, int]] = {
    **{col: (1, 4) for col in ORDINAL_1_TO_4_COLUMNS},
    "Education": (1, 5),
    "JobLevel": (1, 5),
    "StockOptionLevel": (0, 3),
}

REQUIRED_COLUMNS = [
    "Age",
    "Attrition",
    "BusinessTravel",
    "DailyRate",
    "Department",
    "DistanceFromHome",
    "Education",
    "EducationField",
    "EnvironmentSatisfaction",
    "Gender",
    "HourlyRate",
    "JobInvolvement",
    "JobLevel",
    "JobRole",
    "JobSatisfaction",
    "MaritalStatus",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "OverTime",
    "PercentSalaryHike",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StockOptionLevel",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "WorkLifeBalance",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]

NUMERIC_COLUMNS = [
    "Age",
    "Attrition",
    "DailyRate",
    "DistanceFromHome",
    "Education",
    "EnvironmentSatisfaction",
    "HourlyRate",
    "JobInvolvement",
    "JobLevel",
    "JobSatisfaction",
    "MonthlyIncome",
    "MonthlyRate",
    "NumCompaniesWorked",
    "PercentSalaryHike",
    "PerformanceRating",
    "RelationshipSatisfaction",
    "StockOptionLevel",
    "TotalWorkingYears",
    "TrainingTimesLastYear",
    "WorkLifeBalance",
    "YearsAtCompany",
    "YearsInCurrentRole",
    "YearsSinceLastPromotion",
    "YearsWithCurrManager",
]

ALLOWED_CATEGORICAL_VALUES: dict[str, set[str]] = {
    "OverTime": {"Yes", "No"},
    "BusinessTravel": {"Non-Travel", "Travel_Rarely", "Travel_Frequently"},
}

TRAVEL_WEIGHTS: dict[str, float] = {
    "Non-Travel": 0.0,
    "Travel_Rarely": 0.5,
    "Travel_Frequently": 1.0,
}

DIMENSION_LABELS: dict[str, str] = {
    "JobInvolvement": "Job Involvement",
    "JobSatisfaction": "Job Satisfaction",
    "EnvironmentSatisfaction": "Environment Satisfaction",
    "RelationshipSatisfaction": "Relationship Satisfaction",
    "WorkLifeBalance": "Work-Life Balance",
}

EDUCATION_LABELS: dict[int, str] = {
    1: "Below College",
    2: "College",
    3: "Bachelor",
    4: "Master",
    5: "Doctor",
}

TRAVEL_LABELS: dict[str, str] = {
    "Non-Travel": "Non-Travel",
    "Travel_Rarely": "Travel Rarely",
    "Travel_Frequently": "Travel Frequently",
}

# Thresholds and weights
LOW_WLB_CUTOFF = 2
DEFAULT_ENGAGEMENT_THRESHOLD = 45.0
BURNOUT_RISK_ORDER = ["Low", "Medium", "High"]
TRAVEL_ORDER = ["Non-Travel", "Travel Rarely", "Travel Frequently"]
RATING_ORDER = ["1 (Low / Poor)", "2 (Moderate)", "3 (High)", "4 (Very High / Excellent)"]
STAGNATION_ORDER = ["Non-Stagnant", "Stagnant"]
ATTRITION_STATUS_ORDER = ["Stayed", "Left"]
TENURE_BAND_LABELS = ["0-2 yrs", "3-5 yrs", "6-10 yrs", "11+ yrs"]
COMMUTE_BAND_LABELS = ["Short (0-5)", "Medium (6-15)", "Long (16+)"]
ROLE_TENURE_LABELS = ["0-1 yrs", "2-4 yrs", "5-7 yrs", "8+ yrs"]
PROMOTION_GAP_LABELS = ["Recent (0-1 yrs)", "Moderate (2-4 yrs)", "Stagnant (5+ yrs)"]
MANAGER_TENURE_LABELS = ["0 yrs (New Mgr)", "1-2 yrs", "3-5 yrs", "6+ yrs"]
TRAINING_BAND_LABELS = ["0 (None)", "1-2 sessions", "3-4 sessions", "5+ sessions"]
INCOME_QUARTILE_LABELS = ["Q1 (Lowest)", "Q2", "Q3", "Q4 (Highest)"]
STOCK_OPTION_LABELS: dict[int, str] = {
    0: "0 (None)",
    1: "1 (Entry)",
    2: "2 (Mid)",
    3: "3 (High)",
}
PERFORMANCE_LABELS: dict[int, str] = {
    1: "1 (Low)",
    2: "2 (Good)",
    3: "3 (Exceeds Expectations)",
    4: "4 (Outstanding)",
}

# Manager Action Panel alert tier labels
ALERT_TIER_P1 = "P1 - Critical (Burnout + Low Eng.)"
ALERT_TIER_P2 = "P2 - High Priority"
ALERT_TIER_P3 = "P3 - Preventive Watch"
ALERT_TIER_ORDER = [ALERT_TIER_P1, ALERT_TIER_P2, ALERT_TIER_P3]

# WCAG 2.2 AA verified palette aligned with Palo Alto Networks visual accents
PALETTE = {
    "bg": "#0E1117",
    "surface": "#161B22",
    "border": "#30363D",
    "text": "#F0F6FC",
    "muted": "#94A3B8",
    "teal": "#2DD4BF",
    "amber": "#FBBF24",
    "red": "#F87171",
    "accent": "#FA582D",
    "blue": "#38BDF8",
    "purple": "#A78BFA",
    "green": "#2DD4BF",
}

BURNOUT_COLORS = {
    "Low": "#2DD4BF",
    "Medium": "#FBBF24",
    "High": "#F87171",
}

HEATMAP_COLORSCALE: list[list[float | str]] = [
    [0.0, "#1E3A5F"],
    [0.45, "#FBBF24"],
    [1.0, "#DC2626"],
]
