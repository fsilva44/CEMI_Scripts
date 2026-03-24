"""Salary PDF Generator - reads salary data from an Excel file and produces one PDF receipt per employee."""

import logging
import os
from datetime import datetime
from typing import Optional

import pandas as pd
from fpdf import FPDF

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Column normalisation
# ---------------------------------------------------------------------------

# Maps canonical name -> list of accepted variants (lowercase, stripped)
COLUMN_VARIANTS: dict[str, list[str]] = {
    # Employee identity
    "employee_id": ["employee_id", "employee id", "emp_id", "id", "codigo", "legajo"],
    "employee_name": ["employee_name", "employee name", "name", "full_name", "full name", "nombre", "empleado"],
    "position": ["position", "role", "job_title", "job title", "cargo", "puesto", "titulo"],
    "department": ["department", "dept", "area", "departamento", "sector"],
    # Earnings
    "base_salary": ["base_salary", "base salary", "salary", "salario", "salario_base", "sueldo", "gross"],
    "bonus": ["bonus", "bonuses", "bono", "bonificacion", "bonificación"],
    "commission": ["commission", "commissions", "comision", "comisión"],
    "overtime": ["overtime", "overtime_pay", "horas_extra", "extra_hours"],
    # Deductions
    "income_tax": ["income_tax", "income tax", "tax", "irpf", "impuesto", "isr"],
    "social_security": ["social_security", "social security", "ss", "seguridad_social", "inss"],
    "health_insurance": ["health_insurance", "health insurance", "health", "salud", "eps"],
    "other_deductions": ["other_deductions", "other deductions", "deducciones", "deductions"],
    # Net result
    "net_salary": ["net_salary", "net salary", "net", "neto", "salario_neto", "take_home", "liquido", "líquido"],
    # Period metadata
    "pay_period": ["pay_period", "pay period", "period", "periodo", "período", "month", "mes"],
}


def normalize_salary_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Rename DataFrame columns to canonical names using COLUMN_VARIANTS mapping."""
    lower_to_original = {c.lower().strip(): c for c in df.columns}
    rename_map: dict[str, str] = {}
    for canonical, variants in COLUMN_VARIANTS.items():
        for v in variants:
            if v in lower_to_original:
                original = lower_to_original[v]
                if original not in rename_map.values():
                    rename_map[original] = canonical
                break
    return df.rename(columns=rename_map)


def read_salary_excel(path: str) -> pd.DataFrame:
    """Read an Excel file that may have one or multiple sheets and return a unified DataFrame.

    Each row is expected to represent one employee's salary for a given pay period.
    """
    xl = pd.ExcelFile(path)
    frames = []
    for sheet in xl.sheet_names:
        df = xl.parse(sheet)
        if df.empty:
            continue
        df = normalize_salary_columns(df)
        frames.append(df)

    if not frames:
        raise ValueError(f"No data found in {path}")

    combined = pd.concat(frames, ignore_index=True)
    return combined


# ---------------------------------------------------------------------------
# PDF layout helpers
# ---------------------------------------------------------------------------

PRIMARY_COLOR = (30, 80, 160)     # dark blue
ACCENT_COLOR = (240, 245, 255)    # light blue fill
DARK_TEXT = (30, 30, 30)
LIGHT_TEXT = (90, 90, 90)
GREEN_TEXT = (0, 120, 60)


class SalaryReceiptPDF(FPDF):
    """Custom FPDF subclass for salary receipts."""

    def __init__(self, company_name: str, company_address: str, logo_path: Optional[str] = None):
        super().__init__()
        self.company_name = company_name
        self.company_address = company_address
        self.logo_path = logo_path
        self.set_margins(left=15, top=15, right=15)
        self.set_auto_page_break(auto=True, margin=20)

    def header(self):
        # Blue top bar
        self.set_fill_color(*PRIMARY_COLOR)
        self.rect(0, 0, 210, 28, style="F")

        # Logo (if provided)
        x_after_logo = 15
        if self.logo_path and os.path.exists(self.logo_path):
            self.image(self.logo_path, x=15, y=5, h=18)
            x_after_logo = 45

        # Company name
        self.set_xy(x_after_logo, 6)
        self.set_font("Helvetica", "B", 14)
        self.set_text_color(255, 255, 255)
        self.cell(0, 7, self.company_name, ln=True)

        # Company address
        self.set_xy(x_after_logo, 15)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(210, 220, 240)
        self.cell(0, 5, self.company_address)

        self.ln(18)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(*LIGHT_TEXT)
        self.cell(0, 5, f"Page {self.page_no()} — Generated on {datetime.now().strftime('%Y-%m-%d %H:%M')}", align="C")


def _fmt_currency(amount, symbol: str) -> str:
    """Format a numeric amount as a currency string."""
    try:
        return f"{symbol} {float(amount):,.2f}"
    except (TypeError, ValueError):
        return f"{symbol} 0.00"


def _safe_float(val, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _section_header(pdf: FPDF, title: str):
    """Render a shaded section header row."""
    pdf.set_fill_color(*ACCENT_COLOR)
    pdf.set_text_color(*PRIMARY_COLOR)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 8, f"  {title}", ln=True, fill=True)
    pdf.set_text_color(*DARK_TEXT)


def _label_value_row(pdf: FPDF, label: str, value: str, bold_value: bool = False):
    """Render a two-column label / value row."""
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(15)
    pdf.cell(90, 7, f"  {label}", border="B")
    pdf.set_font("Helvetica", "B" if bold_value else "", 9)
    pdf.cell(0, 7, value, border="B", ln=True)


# ---------------------------------------------------------------------------
# Receipt generation
# ---------------------------------------------------------------------------

def generate_receipt_pdf(
    row: pd.Series,
    output_dir: str,
    company_name: str,
    company_address: str,
    currency_symbol: str = "$",
    logo_path: Optional[str] = None,
) -> str:
    """Generate a single salary receipt PDF for one employee row.

    Returns the path to the generated PDF file.
    """
    os.makedirs(output_dir, exist_ok=True)

    # Extract fields with fallbacks
    emp_id = str(row.get("employee_id", "N/A")).strip()
    emp_name = str(row.get("employee_name", "Employee")).strip()
    position = str(row.get("position", "")).strip()
    department = str(row.get("department", "")).strip()
    pay_period = str(row.get("pay_period", datetime.now().strftime("%B %Y"))).strip()

    base_salary = _safe_float(row.get("base_salary"))
    bonus = _safe_float(row.get("bonus"))
    commission = _safe_float(row.get("commission"))
    overtime = _safe_float(row.get("overtime"))
    gross = base_salary + bonus + commission + overtime

    income_tax = _safe_float(row.get("income_tax"))
    social_security = _safe_float(row.get("social_security"))
    health_insurance = _safe_float(row.get("health_insurance"))
    other_deductions = _safe_float(row.get("other_deductions"))
    total_deductions = income_tax + social_security + health_insurance + other_deductions

    # Use provided net or compute it
    net_salary_raw = row.get("net_salary")
    net_salary = _safe_float(net_salary_raw) if net_salary_raw is not None else gross - total_deductions

    # ---- Build PDF ----
    pdf = SalaryReceiptPDF(company_name, company_address, logo_path)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(*PRIMARY_COLOR)
    pdf.cell(0, 10, "SALARY RECEIPT", align="C", ln=True)

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*LIGHT_TEXT)
    pdf.cell(0, 6, f"Pay Period: {pay_period}", align="C", ln=True)
    pdf.ln(4)

    # ---- Employee Info ----
    _section_header(pdf, "Employee Information")
    pdf.ln(1)
    _label_value_row(pdf, "Employee ID", emp_id)
    _label_value_row(pdf, "Full Name", emp_name)
    if position:
        _label_value_row(pdf, "Position", position)
    if department:
        _label_value_row(pdf, "Department", department)
    pdf.ln(5)

    # ---- Earnings ----
    _section_header(pdf, "Earnings")
    pdf.ln(1)
    _label_value_row(pdf, "Base Salary", _fmt_currency(base_salary, currency_symbol))
    if bonus:
        _label_value_row(pdf, "Bonus", _fmt_currency(bonus, currency_symbol))
    if commission:
        _label_value_row(pdf, "Commission", _fmt_currency(commission, currency_symbol))
    if overtime:
        _label_value_row(pdf, "Overtime", _fmt_currency(overtime, currency_symbol))

    # Gross total
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(220, 230, 250)
    pdf.set_x(15)
    pdf.cell(90, 7, "  Total Earnings", fill=True)
    pdf.cell(0, 7, _fmt_currency(gross, currency_symbol), fill=True, ln=True)
    pdf.ln(5)

    # ---- Deductions ----
    _section_header(pdf, "Deductions")
    pdf.ln(1)
    if income_tax:
        _label_value_row(pdf, "Income Tax", _fmt_currency(income_tax, currency_symbol))
    if social_security:
        _label_value_row(pdf, "Social Security", _fmt_currency(social_security, currency_symbol))
    if health_insurance:
        _label_value_row(pdf, "Health Insurance", _fmt_currency(health_insurance, currency_symbol))
    if other_deductions:
        _label_value_row(pdf, "Other Deductions", _fmt_currency(other_deductions, currency_symbol))

    # Total deductions
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(255, 230, 230)
    pdf.set_text_color(180, 30, 30)
    pdf.set_x(15)
    pdf.cell(90, 7, "  Total Deductions", fill=True)
    pdf.cell(0, 7, _fmt_currency(total_deductions, currency_symbol), fill=True, ln=True)
    pdf.ln(5)

    # ---- Net Pay ----
    pdf.set_fill_color(*PRIMARY_COLOR)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_x(15)
    pdf.cell(90, 12, "  NET PAY", fill=True)
    pdf.cell(0, 12, _fmt_currency(net_salary, currency_symbol), fill=True, ln=True)
    pdf.ln(10)

    # ---- Signature area ----
    pdf.set_text_color(*DARK_TEXT)
    pdf.set_font("Helvetica", "", 9)
    # Two signature boxes side by side
    sig_y = pdf.get_y()
    pdf.set_x(20)
    pdf.cell(70, 18, "", border=1)
    pdf.set_x(120)
    pdf.cell(70, 18, "", border=1)
    pdf.ln(2)
    pdf.set_x(20)
    pdf.cell(70, 5, "Employee Signature", align="C")
    pdf.set_x(120)
    pdf.cell(70, 5, "Employer Signature", align="C")

    # Safe file name: replace spaces and slashes in employee name
    safe_name = emp_name.replace(" ", "_").replace("/", "-")
    safe_period = pay_period.replace(" ", "_").replace("/", "-")
    filename = f"salary_receipt_{safe_name}_{safe_period}.pdf"
    out_path = os.path.join(output_dir, filename)
    pdf.output(out_path)
    logger.info("Generated PDF: %s", out_path)
    return out_path


# ---------------------------------------------------------------------------
# Batch processing
# ---------------------------------------------------------------------------

def generate_all_receipts(
    excel_path: str,
    output_dir: str,
    company_name: str,
    company_address: str,
    currency_symbol: str = "$",
    logo_path: Optional[str] = None,
) -> list[str]:
    """Read an Excel file and generate one PDF receipt per employee row.

    Returns a list of paths to the generated PDF files.
    """
    df = read_salary_excel(excel_path)
    if df.empty:
        logger.warning("No rows found in %s", excel_path)
        return []

    generated: list[str] = []
    for idx, row in df.iterrows():
        try:
            pdf_path = generate_receipt_pdf(
                row=row,
                output_dir=output_dir,
                company_name=company_name,
                company_address=company_address,
                currency_symbol=currency_symbol,
                logo_path=logo_path,
            )
            generated.append(pdf_path)
        except Exception as exc:
            logger.error("Failed to generate receipt for row %d: %s", idx, exc)

    logger.info("Generated %d receipt(s) from %s", len(generated), excel_path)
    return generated
