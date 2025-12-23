import logging
import os
import time
from typing import Dict, Optional, Tuple

import requests

from auth import AzureAuthenticator


logger = logging.getLogger(__name__)


class PowerBIExporter:
    """Handle Power BI Paginated Report export to CSV"""

    def __init__(self, authenticator: AzureAuthenticator):
        self.authenticator = authenticator
        self.base_url = "https://api.powerbi.com/v1.0/myorg"
        self.powerbi_scope = "https://analysis.windows.net/.default"
        self.headers = {}

    def _get_headers(self) -> Dict:
        """Get authorization headers with fresh token"""
        token = self.authenticator.get_token(self.powerbi_scope)
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def export_paginated_report(
        self,
        workspace_id: str,
        report_id: str,
        format_type: str = "CSV",
        parameters: Optional[Dict] = None,
    ) -> str:
        """
        Export Power BI Paginated Report to CSV

        Args:
            workspace_id: Power BI workspace ID
            report_id: Power BI paginated report ID
            format_type: Export format (CSV, PDF, XML, etc.)
            parameters: Report filter parameters (optional)

        Returns:
            Export ID for status checking
        """
        headers = self._get_headers()

        # Build export request body
        body = {
            "format": format_type,
            "powerBIReportConfiguration": {},
        }

        # Add parameters if provided
        if parameters:
            body["powerBIReportConfiguration"]["parameterValues"] = [
                {"name": key, "value": value} for key, value in parameters.items()
            ]

        export_url = f"{self.base_url}/reports/{report_id}/ExportTo"

        try:
            logger.info(f"Exporting report {report_id} as {format_type}")
            response = requests.post(
                export_url,
                headers=headers,
                json=body,
                timeout=30,
            )
            response.raise_for_status()

            export_id = response.json()["id"]
            logger.info(f"Export started with ID: {export_id}")
            return export_id

        except requests.exceptions.RequestException as e:
            logger.error(f"Export request failed: {e}")
            raise

    def get_export_status(self, report_id: str, export_id: str) -> Tuple[str, Optional[str]]:
        """
        Check export status and get download URL

        Args:
            report_id: Power BI report ID
            export_id: Export ID from export_paginated_report()

        Returns:
            Tuple of (status, resource_location)
        """
        headers = self._get_headers()

        status_url = f"{self.base_url}/reports/{report_id}/exports/{export_id}"

        try:
            response = requests.get(status_url, headers=headers, timeout=30)
            response.raise_for_status()

            data = response.json()
            status = data.get("status")
            resource_location = data.get("resourceLocation")

            logger.info(f"Export status: {status}")
            return status, resource_location

        except requests.exceptions.RequestException as e:
            logger.error(f"Status check failed: {e}")
            raise

    def download_export(self, resource_location: str, output_file: str) -> bool:
        """
        Download exported file from resource location

        Args:
            resource_location: URL from get_export_status()
            output_file: Local file path to save CSV

        Returns:
            True if successful
        """
        headers = self._get_headers()

        try:
            logger.info(f"Downloading export to {output_file}")
            response = requests.get(
                resource_location,
                headers=headers,
                timeout=60,
            )
            response.raise_for_status()

            # Save to file
            with open(output_file, "wb") as f:
                f.write(response.content)

            file_size = os.path.getsize(output_file)
            logger.info(f"File downloaded successfully ({file_size} bytes)")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"Download failed: {e}")
            raise

    def wait_for_export(
        self,
        report_id: str,
        export_id: str,
        output_file: str,
        max_wait: int = 300,
        check_interval: int = 5,
    ) -> bool:
        """
        Poll export status until complete and download

        Args:
            report_id: Power BI report ID
            export_id: Export ID
            output_file: Output file path
            max_wait: Maximum wait time in seconds (default 5 min)
            check_interval: Check status every N seconds

        Returns:
            True if successful
        """
        elapsed = 0

        while elapsed < max_wait:
            status, resource_location = self.get_export_status(report_id, export_id)

            if status == "Succeeded":
                self.download_export(resource_location, output_file)
                return True
            elif status == "Failed":
                logger.error("Export failed")
                return False

            logger.info(f"Waiting... ({elapsed}s elapsed)")
            time.sleep(check_interval)
            elapsed += check_interval

        logger.error(f"Export timeout after {max_wait}s")
        return False


