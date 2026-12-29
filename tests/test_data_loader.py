"""Unit tests for data loading, schema validation, imputation, and normalization."""

from __future__ import annotations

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
    with pytest.raises(Exception):  # pandas EmptyDataError
        load_raw_dataframe(empty_file)

    header_only = tmp_path / "header_only.csv"
    load_raw_dataframe().head(0).to_csv(header_only, index=False)
    with pytest.raises(ValueError, match="0 rows"):
        load_raw_dataframe(header_only)

    bad_encoding = tmp_path / "non_utf8.csv"
    bad_encoding.write_bytes(b"\xff\xfe\x00\x00")
    with pytest.raises(UnicodeDecodeError):
        load_raw_dataframe(bad_encoding)
