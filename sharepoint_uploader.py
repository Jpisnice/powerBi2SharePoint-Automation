import logging
import os
from datetime import datetime
from typing import Dict, Optional

import requests

from auth import AzureAuthenticator


logger = logging.getLogger(__name__)


class SharePointUploader:
    """Handle SharePoint file uploads using Microsoft Graph API"""

    def __init__(self, authenticator: AzureAuthenticator):
        self.authenticator = authenticator
        self.graph_endpoint = "https://graph.microsoft.com/v1.0"
        self.graph_scope = "https://graph.microsoft.com/.default"

    def _get_headers(self) -> Dict:
        """Get authorization headers"""
        token = self.authenticator.get_token(self.graph_scope)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def get_site_id(self, site_url: str) -> str:
        """
        Get SharePoint site ID from URL

        Args:
            site_url: SharePoint site URL (e.g., "example.sharepoint.com/sites/mysite")

        Returns:
            Site ID
        """
        headers = self._get_headers()

        # Parse site URL
        host_name = site_url.split("/")[0]
        site_path = "/".join(site_url.split("/")[1:])

        api_url = f"{self.graph_endpoint}/sites/{host_name}:/{site_path}"

        try:
            response = requests.get(api_url, headers=headers, timeout=30)
            response.raise_for_status()
            site_id = response.json()["id"]
            logger.info(f"Site ID retrieved: {site_id}")
            return site_id
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get site ID: {e}")
            raise

    def get_drive_id(self, site_id: str, library_name: str) -> str:
        """
        Get SharePoint library (drive) ID

        Args:
            site_id: Site ID from get_site_id()
            library_name: Document library name (e.g., "Documents", "Reports")

        Returns:
            Drive ID
        """
        headers = self._get_headers()

        api_url = f"{self.graph_endpoint}/sites/{site_id}/drives"

        try:
            response = requests.get(api_url, headers=headers, timeout=30)
            response.raise_for_status()

            drives = response.json().get("value", [])

            for drive in drives:
                if drive.get("name") == library_name:
                    drive_id = drive["id"]
                    logger.info(f"Drive ID for '{library_name}': {drive_id}")
                    return drive_id

            raise Exception(f"Library '{library_name}' not found")

        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to get drive ID: {e}")
            raise

    def upload_file(
        self,
        site_id: str,
        drive_id: str,
        local_file: str,
        remote_name: Optional[str] = None,
    ) -> bool:
        """
        Upload file to SharePoint using session-based upload (supports large files)

        Args:
            site_id: Site ID
            drive_id: Drive ID
            local_file: Local file path
            remote_name: Remote file name (defaults to local filename)

        Returns:
            True if successful
        """
        if not os.path.exists(local_file):
            logger.error(f"Local file not found: {local_file}")
            return False

        if remote_name is None:
            remote_name = os.path.basename(local_file)

        headers = self._get_headers()

        try:
            file_size = os.path.getsize(local_file)
            logger.info(f"Uploading {remote_name} ({file_size} bytes)")

            # Create upload session
            session_url = (
                f"{self.graph_endpoint}/drives/{drive_id}/root:/" f"{remote_name}:/createUploadSession"
            )

            session_body = {
                "@microsoft.graph.conflictBehavior": "replace",
                "description": f"Automated export - {datetime.now().isoformat()}",
                "fileSystemInfo": {"@odata.type": "microsoft.graph.fileSystemInfo"},
                "name": remote_name,
            }

            response = requests.post(
                session_url,
                headers=headers,
                json=session_body,
                timeout=30,
            )
            response.raise_for_status()

            upload_url = response.json()["uploadUrl"]
            logger.info("Upload session created")

            # Upload file in chunks
            CHUNK_SIZE = 10 * 1024 * 1024  # 10MB chunks

            with open(local_file, "rb") as f:
                start = 0
                chunk_num = 0

                while True:
                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break

                    bytes_read = len(chunk)
                    end = start + bytes_read - 1
                    upload_range = f"bytes {start}-{end}/{file_size}"

                    chunk_headers = {
                        "Content-Length": str(bytes_read),
                        "Content-Range": upload_range,
                    }

                    response = requests.put(
                        upload_url,
                        headers=chunk_headers,
                        data=chunk,
                        timeout=60,
                    )
                    response.raise_for_status()

                    logger.info(f"Uploaded chunk {chunk_num} ({upload_range})")

                    start += bytes_read
                    chunk_num += 1

            logger.info(f"File {remote_name} uploaded successfully")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"Upload failed: {e}")
            raise


