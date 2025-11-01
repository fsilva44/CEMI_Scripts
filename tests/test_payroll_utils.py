import datetime
import pandas as pd
from payroll_utils import parse_punch_time, apply_fallbacks_and_rounding, compute_worked_minutes, summarize_employee


def test_parse_punch_time_strings():
    assert parse_punch_time("09:00").hour == 9
    assert parse_punch_time("17:30").minute == 30


def test_apply_fallbacks_and_rounding():
    se = datetime.time(9, 0)
    sx = datetime.time(17, 0)
    # entry within tolerance -> rounded to schedule
    e = datetime.time(9, 10)
    x = datetime.time(16, 50)
    ae, ax = apply_fallbacks_and_rounding(e, x, tolerance_minutes=30)
    assert ae == se
    assert ax == sx


def test_compute_worked_minutes():
    ae = datetime.time(9, 0)
    ax = datetime.time(17, 0)
    minutes = compute_worked_minutes(ae, ax, lunch_hours=1)
    assert minutes == 7 * 60


def test_summarize_employee():
    data = [
        {"Employee ID": "E1", "Employee Name": "Alice", "Date": "2025-08-01", "On-duty": "09:00", "Off-duty": "17:00"},
        {"Employee ID": "E1", "Employee Name": "Alice", "Date": "2025-08-02", "On-duty": "09:30", "Off-duty": "17:00"},
    ]
    df = pd.DataFrame(data)
    # normalize columns first (function under test uses canonical names)
    df = df.rename(columns={"Employee ID": "Employee_ID", "Employee Name": "Employee_Name", "On-duty": "On-duty", "Off-duty": "Off-duty"})
    # Use normalize_columns behavior indirectly by placing canonical-like columns
    # Call summarize_employee after mapping
    # adapt to payroll_utils expectations
    df = df.rename(columns={"On-duty": "Entry_Punch", "Off-duty": "Exit_Punch"})

    summary_df, per_emp = summarize_employee(df)
    assert "E1" in per_emp
    assert summary_df.loc[summary_df["Employee_ID"] == "E1", "Total_Worked_Minutes"].iloc[0] >= 0


def test_both_missing_counts_absent():
    data = [
        {"Employee_ID": "E1", "Employee_Name": "Alice", "Date": "2025-08-01", "Entry_Punch": None, "Exit_Punch": None},
    ]
    df = pd.DataFrame(data)
    summary_df, per_emp = summarize_employee(df)
    # per-employee detail should have one row with 0 minutes
    det = per_emp.get("E1")
    assert det is not None
    assert int(det["Total_Worked_Minutes"].iloc[0]) == 0
    # summary should reflect 0 total minutes
    assert int(summary_df.loc[summary_df["Employee_ID"] == "E1", "Total_Worked_Minutes"].iloc[0]) == 0
