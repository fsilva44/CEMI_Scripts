"""Google Drive Watcher - monitors a folder for new Excel files and manages file I/O."""

import io
import json
import logging
import os
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload

logger = logging.getLogger(__name__)

# Only request the permissions we need
SCOPES = ["https://www.googleapis.com/auth/drive"]


class GoogleDriveWatcher:
    """Handles all interactions with the Google Drive API."""

    def __init__(self, credentials_file: str = "credentials.json", token_file: str = "token.json"):
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.service = self._authenticate()

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def _authenticate(self):
        """Authenticate via OAuth 2.0 and return a Drive API service object."""
        creds = None

        if os.path.exists(self.token_file):
            creds = Credentials.from_authorized_user_file(self.token_file, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_file):
                    raise FileNotFoundError(
                        f"Google credentials file not found: '{self.credentials_file}'. "
                        "Follow the setup instructions in SETUP.md to create it."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(self.credentials_file, SCOPES)
                creds = flow.run_local_server(port=0)

            with open(self.token_file, "w") as token:
                token.write(creds.to_json())

        return build("drive", "v3", credentials=creds)

    # ------------------------------------------------------------------
    # Folder operations
    # ------------------------------------------------------------------

    def list_excel_files(self, folder_id: str) -> list[dict]:
        """Return a list of Excel file metadata dicts in the given folder.

        Each dict has keys: id, name, createdTime, modifiedTime.
        """
        mime_types = [
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # .xlsx
            "application/vnd.ms-excel",  # .xls
        ]
        mime_query = " or ".join(f"mimeType='{m}'" for m in mime_types)
        query = f"'{folder_id}' in parents and ({mime_query}) and trashed=false"

        try:
            result = (
                self.service.files()
                .list(
                    q=query,
                    spaces="drive",
                    fields="files(id, name, createdTime, modifiedTime)",
                    orderBy="createdTime desc",
                )
                .execute()
            )
            return result.get("files", [])
        except HttpError as e:
            logger.error("Failed to list files in folder %s: %s", folder_id, e)
            raise

    def create_folder(self, name: str, parent_folder_id: str) -> str:
        """Create a subfolder under parent_folder_id and return its ID."""
        metadata = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [parent_folder_id],
        }
        folder = self.service.files().create(body=metadata, fields="id").execute()
        return folder["id"]

    def get_or_create_subfolder(self, name: str, parent_folder_id: str) -> str:
        """Return the ID of a subfolder by name, creating it if it doesn't exist."""
        query = (
            f"'{parent_folder_id}' in parents "
            f"and name='{name}' "
            f"and mimeType='application/vnd.google-apps.folder' "
            f"and trashed=false"
        )
        result = self.service.files().list(q=query, fields="files(id, name)").execute()
        files = result.get("files", [])
        if files:
            return files[0]["id"]
        return self.create_folder(name, parent_folder_id)

    # ------------------------------------------------------------------
    # File download / upload
    # ------------------------------------------------------------------

    def download_file(self, file_id: str, dest_path: str) -> str:
        """Download a file by ID to dest_path. Returns dest_path."""
        request = self.service.files().get_media(fileId=file_id)
        os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
        with open(dest_path, "wb") as fh:
            downloader = MediaIoBaseDownload(fh, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
        logger.info("Downloaded file %s to %s", file_id, dest_path)
        return dest_path

    def upload_file(self, local_path: str, folder_id: str, mime_type: str = "application/pdf") -> str:
        """Upload a local file to a Drive folder. Returns the uploaded file's ID."""
        file_name = os.path.basename(local_path)
        metadata = {"name": file_name, "parents": [folder_id]}
        media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)
        uploaded = (
            self.service.files()
            .create(body=metadata, media_body=media, fields="id, name")
            .execute()
        )
        logger.info("Uploaded %s -> Drive file ID: %s", file_name, uploaded["id"])
        return uploaded["id"]

    # ------------------------------------------------------------------
    # Processed-files tracking
    # ------------------------------------------------------------------

    @staticmethod
    def load_processed_ids(state_file: str) -> set:
        """Load the set of already-processed Drive file IDs from a JSON state file."""
        if os.path.exists(state_file):
            with open(state_file) as f:
                return set(json.load(f))
        return set()

    @staticmethod
    def save_processed_ids(state_file: str, processed: set) -> None:
        """Persist the set of processed Drive file IDs to a JSON state file."""
        with open(state_file, "w") as f:
            json.dump(list(processed), f, indent=2)
