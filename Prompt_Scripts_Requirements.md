### 📄 Script Requirements: Monthly Work Time Extraction

**Objective:**  
Create a script that processes biometric attendance data and calculates total time worked per employee for a given month, including detailed per-day breakdowns.

---

### 🔧 Inputs

1. **Biometric data file:**  
   - File name: `attendance.xlsx`  
   - Contains daily attendance records for multiple employees.  
   - Entry and exit times may appear under labels such as:
     - `On-duty`
     - `Off-duty`
     - `Check-In`
     - `Check-Out`



---

### 🧠 Processing Logic

For each employee and each day of the target month:

1. **Extract entry and exit times** from the biometric report using any of the available labels (`On-duty`, `Check-In`, etc.).

2. **Fallback logic for missing punches:**
   - If **entry time is missing** (not under check-in nor on-duty columns), substitute with:  
     9:00
   - If **exit time is missing** (not under check-out nor off-duty columns), substitute with:  
     17:00
    - If **both entry and exit are missing** for a day, treat the day as an *absence* and do NOT apply fallback times; worked minutes for that day = 0.

3. **Apply tolerance rounding:**
   - Define a variable `tolerance_minutes` (e.g., 30).
   - If actual entry is within `+tolerance` of scheduled entry, round down to scheduled entry.
   - If actual exit is within `−tolerance` of scheduled exit, round up to scheduled exit.

4. **Calculate daily worked time:**
   - `Worked Minutes = Exit Time Final − Entry Time Final − Lunch Time`
   - Define `Lunch_Time = 1 hour` (fixed deduction per day)

5. **Aggregate monthly totals:**
   - Sum all daily worked minutes for each employee.

---

### 📊 Outputs

#### 1. **Monthly summary sheet**
A table showing total time worked per employee:

| Employee_ID | Employee_Name | Total_Worked_Minutes | Total_Worked_Hours |
|-------------|----------------|-----------------------|---------------------|

#### 2. **Detailed per-employee sheets**
For each employee, generate a separate sheet containing their daily breakdown for the month:

| Employee_ID | Employee_Name | Entry_Time_Punch | Exit_Time_Punch | Entry_Time_Final | Exit_Time_Final | Total_Worked_Minutes | Total_Worked_Hours |
|-------------|----------------|------------------|------------------|------------------|------------------|-----------------------|---------------------|

- `Entry_Time_Punch` and `Exit_Time_Punch`: raw times from biometric report  
- `Entry_Time_Final` and `Exit_Time_Final`: adjusted times after applying rounding  
- `Total_Worked_Minutes`: calculated as `Exit_Time_Final − Entry_Time_Final − Lunch_Time`  
- `Total_Worked_Hours`: converted from minutes, rounded to 2 decimals  
- `Lunch_Time`: fixed at 1 hour (60 minutes)

#### Save output files in a subfolder named 'output'

---

### ✅ Summary of Variables

- `attendance.xlsx`: Source of punch data  
- `tolerance_minutes`: Default = 30  
- `lunch_hours`: Default = 1  
- `month`: Target month to process (e.g., August 2025)

