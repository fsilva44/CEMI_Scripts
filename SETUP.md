# Salary Receipt Agent — Setup Guide

## Overview

The agent watches a Google Drive folder for new Excel salary files.
When a new file appears it generates one PDF receipt per employee and
uploads them back to Drive automatically.

---

## 1. Install dependencies

```bash
pip install -r requirements.txt
```

---

## 2. Create Google Cloud credentials

### 2.1 Create a project

1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Click **Select a project → New Project**, give it a name (e.g. `salary-agent`), and click **Create**.

### 2.2 Enable the Drive API

1. In the left menu go to **APIs & Services → Library**.
2. Search for **Google Drive API** and click **Enable**.

### 2.3 Create OAuth 2.0 credentials

1. Go to **APIs & Services → Credentials**.
2. Click **Create Credentials → OAuth client ID**.
3. If prompted, configure the **OAuth consent screen** first:
   - User type: **External** (or Internal if your account is a Google Workspace org).
   - Fill in App name and your email, then save.
4. Back in **Create OAuth client ID**:
   - Application type: **Desktop app**.
   - Name it anything (e.g. `salary-agent-desktop`).
   - Click **Create**.
5. Click **Download JSON** and save the file as `credentials.json` in the project root (next to `salary_receipt_agent.py`).

> **Important:** Add `credentials.json` and `token.json` to `.gitignore` — never commit them.

---

## 3. Find your Google Drive folder IDs

1. Open [Google Drive](https://drive.google.com) in your browser.
2. Navigate to the folder where you'll paste salary Excel files.
3. Copy the folder ID from the URL:
   ```
   https://drive.google.com/drive/folders/1AbCdEfGhIjKlMnOpQrStUv
                                          ^^^^^^^^^^^^^^^^^^^^^^^^
                                          This is your watch_folder_id
   ```
4. Paste it in `config.yaml` under `google_drive.watch_folder_id`.

---

## 4. Configure the agent

Edit `config.yaml`:

```yaml
google_drive:
  watch_folder_id: "1AbCdEfGhIjKlMnOpQrStUv"   # <-- your folder ID
  poll_interval_seconds: 60                      # check every 60 seconds

company:
  name: "CEMI"
  address: "Your Street, City, Country"
  logo_path: ""   # optional: path to a PNG/JPG logo

salary_receipt:
  currency_symbol: "$"
```

---

## 5. First run (OAuth authorisation)

The first time you run the agent it will open a browser window asking you
to authorise access to your Google Drive. After you approve, a `token.json`
file is saved locally and reused automatically in future runs.

```bash
python salary_receipt_agent.py --once
```

Follow the browser prompt, then check the `output/receipts/` folder and
your Drive output folder for the generated PDFs.

---

## 6. Running modes

| Command | Behaviour |
|---------|-----------|
| `python salary_receipt_agent.py` | Continuous polling loop (recommended for servers) |
| `python salary_receipt_agent.py --once` | Check once for new files and exit |
| `python salary_receipt_agent.py --local salary.xlsx` | Generate PDFs from a local file without Drive |

---

## 7. Expected Excel format

The agent is flexible about column names. Supported variants:

| Field | Accepted column names |
|-------|-----------------------|
| Employee ID | `employee_id`, `Employee ID`, `emp_id`, `id`, `legajo` |
| Employee Name | `employee_name`, `Employee Name`, `name`, `nombre` |
| Position | `position`, `role`, `job_title`, `cargo` |
| Department | `department`, `dept`, `area` |
| Base Salary | `base_salary`, `salary`, `salario`, `sueldo` |
| Bonus | `bonus`, `bono` |
| Commission | `commission`, `comision` |
| Overtime | `overtime` |
| Income Tax | `income_tax`, `tax`, `irpf` |
| Social Security | `social_security`, `ss` |
| Health Insurance | `health_insurance`, `health` |
| Other Deductions | `other_deductions`, `deductions` |
| Net Salary | `net_salary`, `net`, `neto` |
| Pay Period | `pay_period`, `period`, `month`, `mes` |

**Minimum required columns:** `employee_name` + `base_salary` (or `net_salary`).

All other columns are optional — the PDF will simply omit rows for missing data.

---

## 8. Add to .gitignore

```
credentials.json
token.json
.processed_files.json
output/receipts/
salary_agent.log
```

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `credentials.json not found` | Download it from Google Cloud Console (step 2.3) |
| `Access blocked` during OAuth | In the consent screen, add your Gmail as a **test user** |
| PDFs not uploading | Check that the Drive folder ID is correct and the account has edit access |
| Agent processes the same file twice | Delete `.processed_files.json` to reset state |
