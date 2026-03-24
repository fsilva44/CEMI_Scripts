"""Salary Receipt Agent

Main entry point.  Polls a Google Drive folder for new Excel files and
generates one PDF salary receipt per employee row, then uploads the PDFs
back to Drive.

Usage:
    python salary_receipt_agent.py                    # run the polling loop
    python salary_receipt_agent.py --once             # process new files once and exit
    python salary_receipt_agent.py --local path.xlsx  # generate receipts from a local file (no Drive)
"""

import argparse
import logging
import os
import sys
import time
import tempfile
from pathlib import Path

import yaml

from google_drive_watcher import GoogleDriveWatcher
from salary_pdf_generator import generate_all_receipts

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("salary_agent.log"),
    ],
)
logger = logging.getLogger("salary_receipt_agent")

# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

DEFAULT_CONFIG = {
    "google_drive": {
        "watch_folder_id": "",
        "output_folder_id": "",   # if blank, uploads to a subfolder of watch_folder
        "output_subfolder_name": "salary_receipts",
        "poll_interval_seconds": 60,
        "credentials_file": "credentials.json",
        "token_file": "token.json",
        "state_file": ".processed_files.json",
    },
    "company": {
        "name": "My Company",
        "address": "123 Main Street, City, Country",
        "logo_path": "",
    },
    "salary_receipt": {
        "currency_symbol": "$",
        "local_output_dir": "output/receipts",
    },
}


def load_config(config_path: str = "config.yaml") -> dict:
    """Load YAML config and merge with defaults."""
    config = DEFAULT_CONFIG.copy()
    if os.path.exists(config_path):
        with open(config_path) as f:
            user_config = yaml.safe_load(f) or {}
        # Deep merge top-level sections
        for section, values in user_config.items():
            if section in config and isinstance(config[section], dict):
                config[section].update(values)
            else:
                config[section] = values
        logger.info("Loaded config from %s", config_path)
    else:
        logger.warning("Config file '%s' not found — using defaults.", config_path)
    return config


# ---------------------------------------------------------------------------
# Core agent logic
# ---------------------------------------------------------------------------

def process_excel_file(
    excel_path: str,
    config: dict,
    drive: GoogleDriveWatcher | None,
    output_folder_id: str | None,
) -> list[str]:
    """Generate PDF receipts from an Excel file and optionally upload to Drive.

    Returns a list of generated PDF paths.
    """
    company = config["company"]
    receipt_cfg = config["salary_receipt"]

    output_dir = receipt_cfg.get("local_output_dir", "output/receipts")
    os.makedirs(output_dir, exist_ok=True)

    logo = company.get("logo_path") or None
    if logo and not os.path.exists(logo):
        logger.warning("Logo file not found: %s — skipping logo.", logo)
        logo = None

    pdf_paths = generate_all_receipts(
        excel_path=excel_path,
        output_dir=output_dir,
        company_name=company["name"],
        company_address=company["address"],
        currency_symbol=receipt_cfg.get("currency_symbol", "$"),
        logo_path=logo,
    )

    if drive and output_folder_id and pdf_paths:
        logger.info("Uploading %d PDF(s) to Google Drive folder %s …", len(pdf_paths), output_folder_id)
        for pdf_path in pdf_paths:
            try:
                drive.upload_file(pdf_path, output_folder_id)
            except Exception as exc:
                logger.error("Failed to upload %s: %s", pdf_path, exc)

    return pdf_paths


def resolve_output_folder(drive: GoogleDriveWatcher, config: dict) -> str:
    """Return the Drive folder ID where PDFs should be uploaded."""
    gd = config["google_drive"]
    output_folder_id = gd.get("output_folder_id", "").strip()
    if output_folder_id:
        return output_folder_id
    # Auto-create a subfolder inside the watch folder
    subfolder_name = gd.get("output_subfolder_name", "salary_receipts")
    return drive.get_or_create_subfolder(subfolder_name, gd["watch_folder_id"])


def run_once(config: dict) -> None:
    """Check for new Excel files and process them, then return."""
    gd_cfg = config["google_drive"]
    watch_folder_id = gd_cfg["watch_folder_id"].strip()
    if not watch_folder_id:
        logger.error("watch_folder_id is not configured. Edit config.yaml and set google_drive.watch_folder_id.")
        sys.exit(1)

    state_file = gd_cfg.get("state_file", ".processed_files.json")
    processed = GoogleDriveWatcher.load_processed_ids(state_file)

    drive = GoogleDriveWatcher(
        credentials_file=gd_cfg.get("credentials_file", "credentials.json"),
        token_file=gd_cfg.get("token_file", "token.json"),
    )

    output_folder_id = resolve_output_folder(drive, config)

    files = drive.list_excel_files(watch_folder_id)
    new_files = [f for f in files if f["id"] not in processed]

    if not new_files:
        logger.info("No new Excel files found in folder %s.", watch_folder_id)
        return

    logger.info("Found %d new Excel file(s).", len(new_files))

    with tempfile.TemporaryDirectory() as tmp_dir:
        for file_meta in new_files:
            file_id = file_meta["id"]
            file_name = file_meta["name"]
            logger.info("Processing: %s (id=%s)", file_name, file_id)
            local_path = os.path.join(tmp_dir, file_name)
            try:
                drive.download_file(file_id, local_path)
                pdfs = process_excel_file(local_path, config, drive, output_folder_id)
                logger.info("Generated %d receipt(s) for %s", len(pdfs), file_name)
                processed.add(file_id)
            except Exception as exc:
                logger.error("Error processing file %s: %s", file_name, exc)

    GoogleDriveWatcher.save_processed_ids(state_file, processed)


def run_loop(config: dict) -> None:
    """Poll Google Drive indefinitely, processing new files as they appear."""
    interval = int(config["google_drive"].get("poll_interval_seconds", 60))
    logger.info("Starting polling loop (interval: %ds) — press Ctrl+C to stop.", interval)
    while True:
        try:
            run_once(config)
        except KeyboardInterrupt:
            logger.info("Stopped by user.")
            break
        except Exception as exc:
            logger.error("Unexpected error in polling loop: %s", exc, exc_info=True)
        logger.info("Sleeping %ds until next check …", interval)
        time.sleep(interval)


def run_local(excel_path: str, config: dict) -> None:
    """Generate receipts from a local Excel file without any Google Drive interaction."""
    if not os.path.exists(excel_path):
        logger.error("File not found: %s", excel_path)
        sys.exit(1)
    pdfs = process_excel_file(excel_path, config, drive=None, output_folder_id=None)
    if pdfs:
        output_dir = config["salary_receipt"].get("local_output_dir", "output/receipts")
        logger.info("Done. %d receipt(s) saved to: %s", len(pdfs), output_dir)
        for p in pdfs:
            print(f"  {p}")
    else:
        logger.warning("No receipts were generated.")


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Salary Receipt Agent — auto-generates PDF salary receipts from Excel files in Google Drive.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--once",
        action="store_true",
        help="Check for new files once and exit (default is to run in a continuous polling loop).",
    )
    mode.add_argument(
        "--local",
        metavar="EXCEL_PATH",
        help="Generate receipts from a local Excel file without connecting to Google Drive.",
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to the YAML configuration file (default: config.yaml).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    config = load_config(args.config)

    if args.local:
        run_local(args.local, config)
    elif args.once:
        run_once(config)
    else:
        run_loop(config)
