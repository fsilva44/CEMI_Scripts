# Payroll Analyst scripts

This small project converts biometric attendance Excel exports into monthly payroll-friendly reports.

Quick start

1. Create a virtual environment and install dependencies:

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt
```

2. Run the generator (example):

```powershell
python generate_reports.py --month 2025-08 --input attendance.xlsx --out output
```

Notes and assumptions
- The authoritative business rules live in `Prompt_Scripts_Requirements.md`.
- The scripts attempt to auto-detect common column names. If your `attendance.xlsx` uses different headers, normalize them first or update `normalize_columns` in `payroll_utils.py`.
- Defaults:
  - schedule entry: 09:00
  - schedule exit: 17:00
  - tolerance: 30 minutes
  - lunch deduction: 1 hour

Files created
- `generate_reports.py` — CLI entry point
- `payroll_utils.py` — core helpers and summarization logic
- `requirements.txt` — minimal dependencies

If you'd like, I can add example test data or adapt the column detection to your real `attendance.xlsx` layout—tell me the column names and I'll update the mapper.
