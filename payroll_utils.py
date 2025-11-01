from typing import Optional, Tuple
import datetime
import pandas as pd

# Business defaults (do not change without approval)
SCHEDULE_ENTRY = datetime.time(9, 0)
SCHEDULE_EXIT = datetime.time(17, 0)
DEFAULT_TOLERANCE_MINUTES = 30
DEFAULT_LUNCH_HOURS = 1


def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Map variant column names to canonical names used by the scripts.

    Canonical names produced: Employee_ID, Employee_Name, Date, Entry_Punch, Exit_Punch
    This function will not drop other columns; it will add canonical columns when detected.
    """
    col_map = {}
    lower_cols = {c.lower(): c for c in df.columns}

    # Employee id
    for candidate in ("employee_id", "employee id", "id", "emp_id"):
        if candidate in lower_cols:
            col_map[lower_cols[candidate]] = "Employee_ID"
            break

    # Employee name
    for candidate in ("employee_name", "employee name", "name"):
        if candidate in lower_cols:
            col_map[lower_cols[candidate]] = "Employee_Name"
            break

    # Date
    for candidate in ("date", "day", "punch date", "fecha"):
        if candidate in lower_cols:
            col_map[lower_cols[candidate]] = "Date"
            break

    # Entry/Exit punches - try several variants
    for candidate in ("on-duty", "on_duty", "on duty", "check-in", "check_in", "check in"):
        if candidate in lower_cols:
            col_map[lower_cols[candidate]] = "Entry_Punch"
            break
    for candidate in ("off-duty", "off_duty", "off duty", "check-out", "check_out", "check out"):
        if candidate in lower_cols:
            col_map[lower_cols[candidate]] = "Exit_Punch"
            break

    return df.rename(columns=col_map)


def parse_punch_time(value) -> Optional[datetime.time]:
    """Return a timezone-naive datetime.time from a variety of possible punch values.

    Accepts: datetime.time, datetime.datetime, pandas.Timestamp, numeric (Excel serial), or string like '09:03'.
    Returns None for missing/NaN values.
    """
    if pd.isna(value):
        return None
    if isinstance(value, datetime.time):
        return value
    if isinstance(value, datetime.datetime):
        return value.time()
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime().time()
    # Try parse string
    if isinstance(value, str):
        value = value.strip()
        try:
            # Try ISO-like times
            t = datetime.datetime.strptime(value, "%H:%M").time()
            return t
        except Exception:
            try:
                t = datetime.datetime.fromisoformat(value).time()
                return t
            except Exception:
                return None
    # Numeric values (Excel serial) - pandas often converts them to floats; attempt conversion
    try:
        # pandas may represent times as floats between 0 and 1; multiply by day seconds
        f = float(value)
        if 0.0 <= f < 1.0:
            seconds = int(round(f * 24 * 3600))
            return (datetime.datetime.min + datetime.timedelta(seconds=seconds)).time()
    except Exception:
        pass
    return None


def _time_to_minutes(t: datetime.time) -> int:
    return t.hour * 60 + t.minute


def apply_fallbacks_and_rounding(
    entry: Optional[datetime.time],
    exit: Optional[datetime.time],
    schedule_entry: datetime.time = SCHEDULE_ENTRY,
    schedule_exit: datetime.time = SCHEDULE_EXIT,
    tolerance_minutes: int = DEFAULT_TOLERANCE_MINUTES,
) -> Tuple[datetime.time, datetime.time]:
    """Apply fallback times and tolerance rounding to entry and exit punches.

    - Missing entry -> schedule_entry
    - Missing exit -> schedule_exit
    - If entry within +tolerance of schedule_entry -> set to schedule_entry
    - If exit within -tolerance of schedule_exit -> set to schedule_exit
    Returns adjusted (entry, exit) as times.
    """
    # Fallbacks
    adj_entry = schedule_entry if entry is None else entry
    adj_exit = schedule_exit if exit is None else exit

    # Convert to minutes for difference calculations
    se = _time_to_minutes(schedule_entry)
    sx = _time_to_minutes(schedule_exit)
    ae = _time_to_minutes(adj_entry)
    ax = _time_to_minutes(adj_exit)

    # If actual entry is within +tolerance of schedule entry (i.e., later but within tolerance), round down
    if ae >= se and (ae - se) <= tolerance_minutes:
        adj_entry = schedule_entry
    # If actual exit is within -tolerance of schedule exit (i.e., earlier but within tolerance), round up
    if ax <= sx and (sx - ax) <= tolerance_minutes:
        adj_exit = schedule_exit

    return adj_entry, adj_exit


def compute_worked_minutes(adj_entry: datetime.time, adj_exit: datetime.time, lunch_hours: float = DEFAULT_LUNCH_HOURS) -> int:
    """Compute worked minutes for a single day given adjusted entry/exit times and lunch deduction.

    If entry > exit, returns 0 (invalid day). Lunch is subtracted in minutes.
    """
    ae = datetime.datetime.combine(datetime.date.today(), adj_entry)
    ax = datetime.datetime.combine(datetime.date.today(), adj_exit)
    if ax <= ae:
        return 0
    total_minutes = int((ax - ae).total_seconds() // 60)
    lunch_minutes = int(round(lunch_hours * 60))
    worked = max(0, total_minutes - lunch_minutes)
    return worked


def summarize_employee(df: pd.DataFrame, tolerance_minutes: int = DEFAULT_TOLERANCE_MINUTES, lunch_hours: float = DEFAULT_LUNCH_HOURS):
    """Given a normalized dataframe containing per-day rows with Entry_Punch and Exit_Punch,
    return a tuple (summary_df, per_employee_dfs) where summary_df is a DataFrame with totals
    and per_employee_dfs is a dict keyed by Employee_ID with detailed DataFrames.
    """
    # Ensure canonical columns exist
    required = ["Employee_ID", "Employee_Name", "Date", "Entry_Punch", "Exit_Punch"]
    for c in required:
        if c not in df.columns:
            df[c] = None

    records = []
    per_emp = {}

    for _, row in df.iterrows():
        emp_id = row.get("Employee_ID") or "unknown"
        emp_name = row.get("Employee_Name") or ""
        date = row.get("Date")
        raw_entry = parse_punch_time(row.get("Entry_Punch"))
        raw_exit = parse_punch_time(row.get("Exit_Punch"))

        # New business rule: if both entry and exit are missing, treat as absence and do not apply fallbacks
        if raw_entry is None and raw_exit is None:
            adj_entry = None
            adj_exit = None
            worked_minutes = 0
        else:
            adj_entry, adj_exit = apply_fallbacks_and_rounding(raw_entry, raw_exit, tolerance_minutes=tolerance_minutes)
            worked_minutes = compute_worked_minutes(adj_entry, adj_exit, lunch_hours=lunch_hours)

        rec = {
            "Employee_ID": emp_id,
            "Employee_Name": emp_name,
            "Date": date,
            "Entry_Time_Punch": raw_entry,
            "Exit_Time_Punch": raw_exit,
            "Entry_Time_Final": adj_entry,
            "Exit_Time_Final": adj_exit,
            "Total_Worked_Minutes": worked_minutes,
            "Total_Worked_Hours": round(worked_minutes / 60.0, 2),
        }
        records.append(rec)
        per_emp.setdefault(emp_id, []).append(rec)

    detail_dfs = {eid: pd.DataFrame(rows) for eid, rows in per_emp.items()}
    summary_rows = []
    for eid, det in detail_dfs.items():
        total_minutes = int(det["Total_Worked_Minutes"].sum())
        summary_rows.append({"Employee_ID": eid, "Employee_Name": det.iloc[0].get("Employee_Name", ""), "Total_Worked_Minutes": total_minutes, "Total_Worked_Hours": round(total_minutes / 60.0, 2)})

    summary_df = pd.DataFrame(summary_rows)
    return summary_df, detail_dfs
