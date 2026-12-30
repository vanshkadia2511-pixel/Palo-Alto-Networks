"""Unit tests for data loading, schema validation, imputation, and normalization."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import ENGAGEMENT_DIMENSIONS
from src.data_loader import (
    load_and_prepare_dataset,
    load_raw_dataframe,
    validate_and_normalize_dataframe,
)


def test_load_default_dataset_integrity() -> None:
    df, report = load_and_prepare_dataset()
    assert report.is_valid is True
    assert report.total_rows == 1470
    assert report.total_columns == 31
    assert report.duplicate_rows == 0
    assert sum(report.missing_values_by_col.values()) == 0
    assert "Employee_ID" in df.columns
    assert df["Employee_ID"].iloc[0] == "PAN-0001"
    for col in [*ENGAGEMENT_DIMENSIONS, "WorkLifeBalance"]:
        assert df[f"{col}_Norm"].between(0.0, 100.0).all()
        assert df[col].between(1, 4).all()


def test_missing_columns_raises_value_error(tmp_path) -> None:
    bad_csv = tmp_path / "bad.csv"
    pd.DataFrame({"Age": [30], "Department": ["Sales"]}).to_csv(bad_csv, index=False)
    with pytest.raises(ValueError, match="missing required columns"):
        load_raw_dataframe(bad_csv)


def test_missing_satisfaction_imputation_and_range_clipping() -> None:
    raw = load_raw_dataframe().head(10).copy()
    raw.loc[0, "JobSatisfaction"] = None
    raw.loc[1, "WorkLifeBalance"] = 99  # Out of 1-4 bounds
    norm_df, report = validate_and_normalize_dataframe(raw)
    assert report.missing_values_by_col["JobSatisfaction"] == 1
    assert report.imputed_values_by_col["JobSatisfaction"] == 1
    assert report.out_of_range_counts["WorkLifeBalance"] == 1
    assert norm_df.loc[1, "WorkLifeBalance"] == 4
    assert norm_df["JobSatisfaction"].isna().sum() == 0
    assert bool(norm_df.loc[0, "Imputed_Satisfaction_Flag"]) is True


def test_blank_categoricals_negative_tenure_and_existing_employee_id() -> None:
    raw = load_raw_dataframe().head(6).copy()
    raw.loc[0, "Department"] = None
    raw.loc[1, "JobRole"] = "   "
    raw.loc[2, "OverTime"] = "Maybe"
    raw.loc[3, "YearsAtCompany"] = -4
    raw.loc[4, "DistanceFromHome"] = -2
    raw["Employee_ID"] = ["EMP-1", None, "", "EMP-4", "EMP-5", "EMP-6"]

    norm_df, report = validate_and_normalize_dataframe(raw)
    assert norm_df.loc[0, "Department"] == "Unknown"
    assert norm_df.loc[1, "JobRole"] == "Unknown"
    assert norm_df.loc[3, "YearsAtCompany"] == 0
    assert norm_df.loc[4, "DistanceFromHome"] == 0
    assert norm_df.loc[0, "Employee_ID"] == "EMP-1"
    assert norm_df.loc[1, "Employee_ID"] == "PAN-0002"
    assert norm_df.loc[2, "Employee_ID"] == "PAN-0003"
    assert report.is_valid is False
    assert report.invalid_categorical_counts["OverTime"] == 1


def test_malformed_empty_and_non_utf8_csv_inputs(tmp_path) -> None:
    empty_file = tmp_path / "empty.csv"
    empty_file.write_bytes(b"")
    with pytest.raises(pd.errors.EmptyDataError):
        load_raw_dataframe(empty_file)

    header_only = tmp_path / "header_only.csv"
    load_raw_dataframe().head(0).to_csv(header_only, index=False)
    with pytest.raises(ValueError, match="0 rows"):
        load_raw_dataframe(header_only)

    bad_encoding = tmp_path / "non_utf8.csv"
    bad_encoding.write_bytes(b"\xff\xfe\x00\x00")
    with pytest.raises(UnicodeDecodeError):
        load_raw_dataframe(bad_encoding)


def test_attrition_yes_no_mapping_and_invalid_values() -> None:
    raw = load_raw_dataframe().head(6).copy()
    raw["Attrition"] = pd.Series(["Yes", "No", " yes ", "NO", "Maybe", None], dtype="object")
    norm_df, report = validate_and_normalize_dataframe(raw)
    assert norm_df["Attrition"].tolist() == [1, 0, 1, 0, 0, 0]
    assert report.is_valid is False
    assert report.invalid_categorical_counts["Attrition"] == 1
    assert report.missing_values_by_col["Attrition"] == 2
    assert report.imputed_values_by_col["Attrition"] == 2
    assert any("mapped 4 'Yes'/'No'" in w for w in report.warnings)

    raw_oor = load_raw_dataframe().head(4).copy()
    raw_oor["Attrition"] = [2.0, -1.0, 0.4, 1.0]
    oor_df, oor_report = validate_and_normalize_dataframe(raw_oor)
    assert oor_df["Attrition"].tolist() == [1, 0, 0, 1]
    assert oor_report.out_of_range_counts["Attrition"] == 2
    assert any("rounded 1 fractional" in w for w in oor_report.warnings)


def test_inf_and_negative_numeric_guards_including_training() -> None:
    raw = load_raw_dataframe().head(5).copy()
    raw["YearsAtCompany"] = raw["YearsAtCompany"].astype(float)
    raw["MonthlyIncome"] = raw["MonthlyIncome"].astype(float)
    raw.loc[0, "YearsAtCompany"] = np.inf
    raw.loc[1, "MonthlyIncome"] = -np.inf
    raw.loc[2, "TrainingTimesLastYear"] = -3
    raw.loc[3, "Age"] = -5
    raw.loc[4, "TotalWorkingYears"] = -1

    norm_df, report = validate_and_normalize_dataframe(raw)
    assert np.isfinite(norm_df["YearsAtCompany"]).all()
    assert np.isfinite(norm_df["MonthlyIncome"]).all()
    assert int(norm_df.loc[2, "TrainingTimesLastYear"]) == 0
    assert int(norm_df.loc[3, "Age"]) == 0
    assert int(norm_df.loc[4, "TotalWorkingYears"]) == 0
    assert report.missing_values_by_col["YearsAtCompany"] == 1
    assert report.missing_values_by_col["MonthlyIncome"] == 1
    assert report.out_of_range_counts["TrainingTimesLastYear"] == 1
    assert report.out_of_range_counts["Age"] == 1
    assert report.out_of_range_counts["TotalWorkingYears"] == 1
    assert any("infinite value" in w for w in report.warnings)


def test_negative_clipping_precedes_median_imputation() -> None:
    raw = load_raw_dataframe().head(4).copy()
    raw["YearsAtCompany"] = pd.Series([-10.0, -5.0, np.nan, 4.0], index=raw.index)
    norm_df, report = validate_and_normalize_dataframe(raw)
    assert report.out_of_range_counts["YearsAtCompany"] == 2
    assert report.missing_values_by_col["YearsAtCompany"] == 1
    assert report.imputed_values_by_col["YearsAtCompany"] == 1
    assert float(norm_df.loc[2, "YearsAtCompany"]) == 0.0
    assert (norm_df["YearsAtCompany"] >= 0).all()


def test_fractional_ordinal_rounding_warning() -> None:
    raw = load_raw_dataframe().head(4).copy()
    raw["JobSatisfaction"] = raw["JobSatisfaction"].astype(float)
    raw.loc[0, "JobSatisfaction"] = 2.7
    norm_df, report = validate_and_normalize_dataframe(raw)
    assert int(norm_df.loc[0, "JobSatisfaction"]) == 3
    assert any("JobSatisfaction: rounded 1 fractional value(s)" in w for w in report.warnings)


def test_cross_column_tenure_sanity_warnings_preserve_rows() -> None:
    raw = load_raw_dataframe().head(4).copy()
    raw["YearsAtCompany"] = 2
    raw["YearsInCurrentRole"] = 1
    raw["YearsSinceLastPromotion"] = 1
    raw["YearsWithCurrManager"] = 1
    raw.loc[0, "YearsInCurrentRole"] = 5
    raw.loc[1, "YearsSinceLastPromotion"] = 4
    raw.loc[2, "YearsWithCurrManager"] = 6

    norm_df, report = validate_and_normalize_dataframe(raw)
    assert len(norm_df) == 4
    assert int(norm_df.loc[0, "YearsInCurrentRole"]) == 5
    assert int(norm_df.loc[1, "YearsSinceLastPromotion"]) == 4
    assert int(norm_df.loc[2, "YearsWithCurrManager"]) == 6
    assert any("YearsInCurrentRole: 1 record(s) exceed YearsAtCompany" in w for w in report.warnings)
    assert any("YearsSinceLastPromotion: 1 record(s) exceed YearsAtCompany" in w for w in report.warnings)
    assert any("YearsWithCurrManager: 1 record(s) exceed YearsAtCompany" in w for w in report.warnings)


def test_duplicate_rows_after_strip_blank_cats_and_duplicate_employee_ids() -> None:
    # Part A: duplicate row detection happens after stripping string whitespace
    base = load_raw_dataframe().head(2).copy()
    dup_row = base.iloc[[0]].copy()
    dup_row["Department"] = f"  {dup_row.iloc[0]['Department']}  "
    dup_raw = pd.concat([base, dup_row], ignore_index=True)
    _, dup_report = validate_and_normalize_dataframe(dup_raw)
    assert dup_report.duplicate_rows == 1

    # Part B: blank categoricals are tracked & duplicate Employee_IDs are deduplicated
    id_raw = load_raw_dataframe().head(3).copy()
    id_raw.loc[1, "OverTime"] = "   "
    id_raw["Employee_ID"] = ["EMP-1", "EMP-1", ""]
    norm_df, id_report = validate_and_normalize_dataframe(id_raw)
    assert id_report.missing_values_by_col["OverTime"] == 1
    assert id_report.imputed_values_by_col["OverTime"] == 1
    assert norm_df["Employee_ID"].is_unique
    assert norm_df["Employee_ID"].tolist() == ["EMP-1", "EMP-1-DUP2", "PAN-0003"]
    assert any("deduplicated 1 duplicate ID" in w for w in id_report.warnings)
