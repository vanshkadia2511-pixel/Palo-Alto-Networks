"""Dataset loading, schema validation, missing-value handling, and score normalization."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np
import pandas as pd

from src.config import (
    ALLOWED_CATEGORICAL_VALUES,
    CATEGORICAL_TEXT_COLUMNS,
    DEFAULT_DATASET_PATH,
    NUMERIC_COLUMNS,
    ORDINAL_RANGES,
    REQUIRED_COLUMNS,
    SATISFACTION_AND_WLB_COLUMNS,
)


@dataclass
class DataValidationReport:
    """Audit summary produced during Step 1: Data Validation & Normalization."""

    total_rows: int
    total_columns: int
    missing_columns: list[str]
    duplicate_rows: int
    missing_values_by_col: dict[str, int]
    imputed_values_by_col: dict[str, int]
    out_of_range_counts: dict[str, int]
    invalid_categorical_counts: dict[str, int]
    warnings: list[str]
    is_valid: bool

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to plain dictionary."""
        return asdict(self)


def load_raw_dataframe(source: Path | str | BinaryIO | None = None) -> pd.DataFrame:
    """Load the HR dataset CSV and verify required schema columns.

    Args:
        source: File path or file-like object. Defaults to ``DEFAULT_DATASET_PATH``.

    Returns:
        Raw DataFrame with whitespace-stripped string columns.

    Raises:
        FileNotFoundError: If a path source does not exist.
        ValueError: If the dataset is empty or missing required columns.
    """
    target = DEFAULT_DATASET_PATH if source is None else source
    if isinstance(target, (str, Path)):
        path = Path(target)
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")
        df = pd.read_csv(path, encoding="utf-8-sig")
    else:
        df = pd.read_csv(target, encoding="utf-8-sig")

    if df.empty:
        raise ValueError("Loaded dataset contains 0 rows.")

    df.columns = [str(col).strip() for col in df.columns]
    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            "Dataset is missing required columns: " + ", ".join(missing_cols)
        )

    object_cols = df.select_dtypes(include=["object", "string"]).columns
    for col in object_cols:
        df[col] = df[col].astype("string").str.strip()

    return df


def validate_and_normalize_dataframe(
    raw_df: pd.DataFrame,
) -> tuple[pd.DataFrame, DataValidationReport]:
    """Validate scales, handle missing satisfaction inputs, and normalize ordinal scores.

    Methodology implemented:
      1. Numeric type validation and coercion tracking.
      2. Ordinal range enforcement (1-4 for satisfaction/balance/involvement, 1-5 for Education/JobLevel).
      3. Median imputation for missing ordinal 1-4 values with explicit imputation flagging.
      4. Min-max normalization onto [0, 100] and Z-score standardization for cross-dimension comparability.
    """
    df = raw_df.copy()
    object_cols = df.select_dtypes(include=["object", "string"]).columns
    for col in object_cols:
        df[col] = df[col].astype("string").str.strip()

    warnings: list[str] = []

    duplicate_rows = int(df.duplicated().sum())
    missing_values_by_col: dict[str, int] = {}
    imputed_values_by_col: dict[str, int] = {}
    out_of_range_counts: dict[str, int] = {}
    invalid_categorical_counts: dict[str, int] = {}

    # 1. Numeric casting, Yes/No Attrition mapping, inf guard, and missing-value audit
    for col in NUMERIC_COLUMNS:
        if col == "Attrition":
            attr_clean = df[col].astype("string").str.strip().str.lower()
            raw_non_blank = attr_clean.notna() & attr_clean.ne("").fillna(False)
            yes_mask = attr_clean.eq("yes").fillna(False)
            no_mask = attr_clean.eq("no").fillna(False)
            mapped_yn = int((yes_mask | no_mask).sum())
            if mapped_yn > 0:
                warnings.append(
                    f"Attrition: mapped {mapped_yn} 'Yes'/'No' label(s) to binary 1/0."
                )
            attr_mapped = attr_clean.replace({"yes": "1", "no": "0"})
            numeric_series = pd.to_numeric(attr_mapped, errors="coerce").astype("float64")
            inf_mask = np.isinf(numeric_series.to_numpy(dtype=float, na_value=np.nan))
            inf_count = int(inf_mask.sum())
            if inf_count > 0:
                numeric_series = numeric_series.replace([np.inf, -np.inf], np.nan)
                warnings.append(f"{col}: replaced {inf_count} infinite value(s) with NaN.")
            invalid_attr_mask = (
                raw_non_blank
                & numeric_series.isna()
                & ~pd.Series(inf_mask, index=df.index)
            )
            invalid_attr_count = int(invalid_attr_mask.sum())
            if invalid_attr_count > 0:
                invalid_categorical_counts[col] = invalid_attr_count
                warnings.append(
                    f"Attrition: {invalid_attr_count} invalid value(s) detected and treated as missing."
                )
            df[col] = numeric_series
        else:
            numeric_series = pd.to_numeric(df[col], errors="coerce").astype("float64")
            inf_count = int(
                np.isinf(numeric_series.to_numpy(dtype=float, na_value=np.nan)).sum()
            )
            if inf_count > 0:
                numeric_series = numeric_series.replace([np.inf, -np.inf], np.nan)
                warnings.append(f"{col}: replaced {inf_count} infinite value(s) with NaN.")
            df[col] = numeric_series

        missing_count = int(df[col].isna().sum())
        if missing_count > 0:
            missing_values_by_col[col] = missing_count

    # 2. Validate & normalize ordinal scales
    df["Imputed_Satisfaction_Flag"] = False
    for col, (low, high) in ORDINAL_RANGES.items():
        series = df[col]
        valid_mask = series.notna() & (series >= low) & (series <= high)
        invalid_range = int((series.notna() & ~valid_mask).sum())
        if invalid_range > 0:
            out_of_range_counts[col] = invalid_range
            warnings.append(
                f"{col}: {invalid_range} value(s) outside [{low}, {high}] clipped to valid bounds."
            )
            df[col] = series.clip(lower=low, upper=high)

        missing_ordinal = int(df[col].isna().sum())
        if missing_ordinal > 0:
            median_val = df[col].median()
            fill_val = int(round(median_val)) if pd.notna(median_val) else int((low + high) // 2)
            fill_val = max(low, min(high, fill_val))
            if col in SATISFACTION_AND_WLB_COLUMNS:
                df["Imputed_Satisfaction_Flag"] = df["Imputed_Satisfaction_Flag"] | df[col].isna()
            df[col] = df[col].fillna(fill_val)
            imputed_values_by_col[col] = missing_ordinal
            warnings.append(
                f"{col}: imputed {missing_ordinal} missing value(s) with median ({fill_val})."
            )

        fractional_count = int((df[col] != df[col].round()).sum())
        if fractional_count > 0:
            warnings.append(
                f"{col}: rounded {fractional_count} fractional value(s) to nearest integer."
            )
        df[col] = df[col].round().astype(int)

    # Clip negative values in non-negative numeric columns BEFORE median imputation
    # so negative outliers do not skew imputed medians or inflate out_of_range_counts.
    nonneg_cols = [
        "Age",
        "DailyRate",
        "DistanceFromHome",
        "HourlyRate",
        "MonthlyIncome",
        "MonthlyRate",
        "NumCompaniesWorked",
        "PercentSalaryHike",
        "TotalWorkingYears",
        "TrainingTimesLastYear",
        "YearsAtCompany",
        "YearsInCurrentRole",
        "YearsSinceLastPromotion",
        "YearsWithCurrManager",
    ]
    for nonneg_col in nonneg_cols:
        neg_count = int((df[nonneg_col] < 0).sum())
        if neg_count > 0:
            df[nonneg_col] = df[nonneg_col].clip(lower=0)
            out_of_range_counts[nonneg_col] = out_of_range_counts.get(nonneg_col, 0) + neg_count
            warnings.append(f"{nonneg_col}: clipped {neg_count} negative record(s) to 0.")

    # Non-ordinal numeric missing fallback (only triggered if uploaded file has nulls)
    other_numeric = [c for c in NUMERIC_COLUMNS if c not in ORDINAL_RANGES]
    for col in other_numeric:
        if col == "Attrition":
            attr_non_null = df[col].dropna()
            attr_oor = int(((attr_non_null < 0) | (attr_non_null > 1)).sum())
            if attr_oor > 0:
                out_of_range_counts[col] = attr_oor
                warnings.append(
                    f"Attrition: {attr_oor} value(s) outside [0, 1] clipped to valid bounds."
                )
                df[col] = df[col].clip(lower=0, upper=1)
            attr_non_null = df[col].dropna()
            attr_frac = int((attr_non_null != attr_non_null.round()).sum())
            if attr_frac > 0:
                warnings.append(
                    f"Attrition: rounded {attr_frac} fractional value(s) to binary integer."
                )

        missing_other = int(df[col].isna().sum())
        if missing_other > 0:
            if col == "Attrition":
                df[col] = df[col].fillna(0)
            else:
                med = df[col].median()
                df[col] = df[col].fillna(0 if pd.isna(med) else med)
            imputed_values_by_col[col] = missing_other
            warnings.append(f"{col}: imputed {missing_other} non-ordinal missing value(s).")

    df["Attrition"] = df["Attrition"].clip(0, 1).round().astype(int)

    # 3. Validate critical categorical columns & sanitize grouping text fields
    for col, allowed in ALLOWED_CATEGORICAL_VALUES.items():
        cleaned = df[col].astype("string").str.strip()
        blank_mask = cleaned.isna() | cleaned.eq("").fillna(False)
        missing_cat = int(blank_mask.sum())
        if missing_cat > 0:
            missing_values_by_col[col] = missing_cat
            imputed_values_by_col[col] = missing_cat
            warnings.append(
                f"{col}: filled {missing_cat} blank/missing categorical value(s) with 'Unknown'."
            )
        df[col] = cleaned.mask(blank_mask, "Unknown").astype(str)
        invalid_mask = ~df[col].isin(allowed)
        invalid_cnt = int(invalid_mask.sum())
        if invalid_cnt > 0:
            invalid_categorical_counts[col] = invalid_cnt
            warnings.append(
                f"{col}: {invalid_cnt} unexpected categorical value(s) detected."
            )

    for col in CATEGORICAL_TEXT_COLUMNS:
        if col in df.columns:
            cleaned = df[col].astype("string").str.strip()
            blank_mask = cleaned.isna() | cleaned.eq("").fillna(False)
            missing_text = int(blank_mask.sum())
            if missing_text > 0:
                missing_values_by_col[col] = missing_text
                imputed_values_by_col[col] = missing_text
                df[col] = cleaned.mask(blank_mask, "Unknown").astype(str)
                warnings.append(
                    f"{col}: filled {missing_text} blank/missing categorical value(s) with 'Unknown'."
                )
            else:
                df[col] = cleaned.astype(str)

    # 4. Deterministic privacy-preserving row identifier (dataset omits EmployeeID/PII)
    width = max(4, len(str(len(df))))
    generated_ids = [f"PAN-{i + 1:0{width}d}" for i in range(len(df))]
    if "Employee_ID" not in df.columns:
        df.insert(0, "Employee_ID", generated_ids)
    else:
        raw_ids = df["Employee_ID"].astype("string").str.strip()
        blank_id_mask = raw_ids.isna() | raw_ids.eq("").fillna(False)
        blank_id_count = int(blank_id_mask.sum())
        if blank_id_count > 0:
            warnings.append(
                f"Employee_ID: filled {blank_id_count} blank/missing identifier(s) with PAN-* IDs."
            )
        resolved_ids = raw_ids.mask(
            blank_id_mask, pd.Series(generated_ids, index=df.index, dtype="string")
        ).astype(str)
        dup_id_count = int(resolved_ids.duplicated(keep="first").sum())
        if dup_id_count > 0:
            seen_counts: dict[str, int] = {}
            used_ids: set[str] = set()
            deduped_ids: list[str] = []
            for emp_id in resolved_ids.tolist():
                if emp_id not in used_ids:
                    used_ids.add(emp_id)
                    deduped_ids.append(emp_id)
                    seen_counts[emp_id] = 1
                else:
                    suffix = seen_counts.get(emp_id, 1) + 1
                    candidate = f"{emp_id}-DUP{suffix}"
                    while candidate in used_ids:
                        suffix += 1
                        candidate = f"{emp_id}-DUP{suffix}"
                    seen_counts[emp_id] = suffix
                    used_ids.add(candidate)
                    deduped_ids.append(candidate)
            resolved_ids = pd.Series(deduped_ids, index=df.index, dtype="object")
            warnings.append(
                f"Employee_ID: detected and deterministically deduplicated {dup_id_count} duplicate ID(s)."
            )
        df["Employee_ID"] = resolved_ids.astype(str)

    # 5. Min-Max [0, 100] normalization & Z-score standardization for 1-4 scales
    for col in SATISFACTION_AND_WLB_COLUMNS:
        df[f"{col}_Norm"] = ((df[col].astype(float) - 1.0) / 3.0) * 100.0
        std = float(df[col].std(ddof=0))
        mean = float(df[col].mean())
        if std > 0:
            df[f"{col}_Z"] = (df[col].astype(float) - mean) / std
        else:
            df[f"{col}_Z"] = 0.0

    # 6. Flag constant columns or limited-range anomalies for transparency
    if df["PerformanceRating"].nunique() <= 2 and int(df["PerformanceRating"].min()) >= 3:
        warnings.append(
            "PerformanceRating contains only ratings 3 and 4 (no 1 or 2 ratings present in source records)."
        )

    # Cross-column logical tenure sanity warnings (do not drop or alter client rows)
    for tenure_col in (
        "YearsInCurrentRole",
        "YearsSinceLastPromotion",
        "YearsWithCurrManager",
    ):
        inconsistent_count = int((df[tenure_col] > df["YearsAtCompany"]).sum())
        if inconsistent_count > 0:
            warnings.append(
                f"{tenure_col}: {inconsistent_count} record(s) exceed YearsAtCompany (kept as-is for review)."
            )

    # Enforce float types on normalized columns cleanly
    norm_cols = [c for c in df.columns if c.endswith("_Norm") or c.endswith("_Z")]
    df[norm_cols] = df[norm_cols].astype(np.float64)

    report = DataValidationReport(
        total_rows=int(len(df)),
        total_columns=int(len(raw_df.columns)),
        missing_columns=[],
        duplicate_rows=duplicate_rows,
        missing_values_by_col=missing_values_by_col,
        imputed_values_by_col=imputed_values_by_col,
        out_of_range_counts=out_of_range_counts,
        invalid_categorical_counts=invalid_categorical_counts,
        warnings=warnings,
        is_valid=len(invalid_categorical_counts) == 0,
    )
    return df, report


def load_and_prepare_dataset(
    source: Path | str | BinaryIO | None = None,
) -> tuple[pd.DataFrame, DataValidationReport]:
    """Convenience loader running Steps 1A (load/schema) and 1B (validate/normalize)."""
    raw_df = load_raw_dataframe(source)
    return validate_and_normalize_dataframe(raw_df)
