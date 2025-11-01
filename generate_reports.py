"""CLI entry point to generate payroll reports from biometric attendance Excel exports.

Usage (example):
    python generate_reports.py --month 2025-08 --input attendance.xlsx --out output/

This script follows the business rules in `Prompt_Scripts_Requirements.md`.
"""
import argparse
import os
from pathlib import Path
import pandas as pd
from payroll_utils import normalize_columns, summarize_employee


def read_attendance(path: Path) -> pd.DataFrame:
    """Read an Excel attendance file. If it has multiple sheets, concatenate them.
    Returns a single DataFrame.
    """
    x = pd.read_excel(path, sheet_name=None)
    if isinstance(x, dict):
        dfs = []
        for name, df in x.items():
            df['__sheet__'] = name
            dfs.append(df)
        return pd.concat(dfs, ignore_index=True, sort=False)
    return x


def write_output(summary_df, per_emp_dfs, out_dir: Path, month: str):
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"summary_{month}.xlsx"
    with pd.ExcelWriter(out_path, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="Summary", index=False)
        for emp_id, df in per_emp_dfs.items():
            # sheet names must be <=31 chars
            sheet_name = str(emp_id)[:31]
            df.to_excel(writer, sheet_name=sheet_name, index=False)
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", required=False, help="Target month in YYYY-MM format. Default: current month")
    parser.add_argument("--input", default="attendance.xlsx", help="Input Excel file (default: attendance.xlsx)")
    parser.add_argument("--out", default="output", help="Output directory (default: output)")
    parser.add_argument("--tolerance", type=int, default=30, help="Tolerance minutes for rounding (default: 30)")
    parser.add_argument("--lunch-hours", type=float, default=1.0, help="Lunch deduction in hours (default: 1)")
    args = parser.parse_args()

    month = args.month or pd.Timestamp.now().strftime("%Y-%m")
    inp = Path(args.input)
    if not inp.exists():
        raise SystemExit(f"Input file not found: {inp}")

    df = read_attendance(inp)
    df = normalize_columns(df)
    summary_df, per_emp_dfs = summarize_employee(df, tolerance_minutes=args.tolerance, lunch_hours=args.lunch_hours)

    out_dir = Path(args.out)
    out_path = write_output(summary_df, per_emp_dfs, out_dir, month)
    print(f"Wrote output to {out_path}")


if __name__ == "__main__":
    main()
