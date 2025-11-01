## Purpose
This file guides AI coding agents (Copilot-style) to be productive in this repository: a small set of Python scripts that process biometric attendance data (`attendance.xlsx`) into monthly payroll-friendly reports.

## Big picture (what the codebase does)
- Input: `attendance.xlsx` — biometric punch data for multiple employees.
- Processing goal: for a target month, compute per-day and per-month worked time per employee, applying fallback times, tolerance rounding, and a fixed lunch deduction.
- Output: Excel files saved under `output/` containing a summary sheet and one detailed sheet per employee.

Key source of truth: `Prompt_Scripts_Requirements.md` — it documents the exact business rules: fallback times (9:00 / 17:00), `tolerance_minutes` (default 30), `lunch_hours` (default 1), accepted punch labels (`On-duty`, `Off-duty`, `Check-In`, `Check-Out`), and expected output sheet structure.

## Useful files to reference
- `Prompt_Scripts_Requirements.md` — business rules and variables (primary spec to follow).
- `attendance.xlsx` — canonical input used by scripts (place sample or real exports here).
- `print('hi').py` — trivial/python entry example; no real processing yet.

## Project-specific conventions and patterns (explicit, discoverable)
- Inputs are Excel files. Prefer `pandas.read_excel(..., sheet_name=None)` to preserve structure.
- Output must be written into an `output/` subfolder. Produce:
  - a summary sheet (one row per employee) and
  - one sheet per employee with the detailed per-day rows.
- Time label mapping: punches may appear under multiple column labels. Check for at least these names when extracting timestamps: `On-duty`, `Off-duty`, `Check-In`, `Check-Out`. Treat them as synonyms when searching columns.
- Fallback logic (must be implemented exactly as documented):
  - Missing entry → use 09:00
  - Missing exit → use 17:00
  - If both entry and exit are missing for a day, treat that day as an absence and DO NOT apply fallbacks — worked minutes should be 0 for that date.
- Rounding/tolerance: use a variable `tolerance_minutes` (default 30). If an actual punch is within ±this tolerance from the scheduled boundary, adjust to the schedule before computing worked time.
- Lunch deduction: a constant `lunch_hours` (default 1) subtracted from daily worked time (convert to minutes internally).

## Inputs / Outputs (contract)
- Inputs: `attendance.xlsx` (Excel); `month` parameter (target month to process).
- Outputs: Excel file(s) in `output/` with:
  - `Summary` sheet: columns [Employee_ID, Employee_Name, Total_Worked_Minutes, Total_Worked_Hours]
  - `{Employee_ID}` sheets: daily rows with columns described in `Prompt_Scripts_Requirements.md` (raw punches, adjusted punches, worked minutes/hours).
- Error modes: if `attendance.xlsx` is missing or malformed, surface a clear exception and do not overwrite existing `output/` files.

## Implementation hints for agents
- Prefer Python + pandas + openpyxl for reading/writing Excel files. Keep scripts compatible with Python 3.8+.
- Reusable helpers to implement early:
  - normalize_columns(df) → maps variant column names to canonical names
  - parse_punch_time(value) → returns timezone-naive datetime.time or None
  - apply_fallbacks_and_rounding(entry, exit, schedule_entry=09:00, schedule_exit=17:00, tolerance_minutes=30)
  - write_output(summary_df, per_emp_dfs, out_path="output/summary_{month}.xlsx")
- Naming: use variable names exactly as in the spec when possible (`tolerance_minutes`, `lunch_hours`, `attendance.xlsx`) to make searches and tests trivial.

## Examples (from this repo)
- Business rule reference: see `Prompt_Scripts_Requirements.md` (contains a sample table layout and explicit defaults: `tolerance_minutes = 30`, `lunch_hours = 1`).
- Input file: `attendance.xlsx` in repository root — scripts should look for this default filename unless overridden.

## Developer workflow notes (discoverable, not assumed)
- This repository currently contains no runnable main script. When adding one, document its CLI (e.g., `python generate_reports.py --month 2025-08 --input attendance.xlsx --out output/`).
- Keep outputs under `output/` and avoid committing generated Excel files to the repo; check `.gitignore` if you add one.

## What not to change without approval
- Business defaults in `Prompt_Scripts_Requirements.md` (fallback times, tolerance, lunch) — these are explicit business rules and should be preserved unless the user requests a change.

## If you need clarification (for a human)
- Ask: Which month/year should be processed by default? (spec leaves `month` parameter open)
- Ask: Should we include timezone handling or treat all timestamps as local/timezone-naive? (spec implies naive times)

---

