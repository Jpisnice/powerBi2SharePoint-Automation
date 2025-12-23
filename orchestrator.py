import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict

from auth import AzureAuthenticator
from powerbi_exporter import PowerBIExporter
from sharepoint_uploader import SharePointUploader


logger = logging.getLogger(__name__)


class AutomationOrchestrator:
    """Orchestrate the entire export and upload workflow"""

    def __init__(self, config: Dict):
        """
        Initialize orchestrator with configuration

        Config format:
        {
            "azure": {
                "tenant_id": "...",
                "client_id": "...",
                "client_secret": "..."
            },
            "powerbi": {
                "report_id": "...",
                "workspace_id": "...",
                "parameters": {"DateRange": "Last30Days"}  # optional
            },
            "sharepoint": {
                "site_url": "example.sharepoint.com/sites/mysite",
                "library_name": "Reports",
                "file_name": "data_export_{timestamp}.csv"
            }
        }
        """
        self.config = config

        # Initialize components
        auth = AzureAuthenticator(
            config["azure"]["tenant_id"],
            config["azure"]["client_id"],
            config["azure"]["client_secret"],
        )

        self.powerbi = PowerBIExporter(auth)
        self.sharepoint = SharePointUploader(auth)

    def run(self) -> bool:
        """Execute full automation workflow"""
        try:
            logger.info("=" * 60)
            logger.info("Starting Power BI → SharePoint Automation")
            logger.info("=" * 60)

            # Step 1: Export from Power BI
            logger.info("\n[Step 1] Exporting from Power BI...")
            export_id = self.powerbi.export_paginated_report(
                workspace_id=self.config["powerbi"]["workspace_id"],
                report_id=self.config["powerbi"]["report_id"],
                format_type="CSV",
                parameters=self.config["powerbi"].get("parameters"),
            )

            # Step 2: Wait for export completion and download
            logger.info("\n[Step 2] Waiting for export and downloading...")
            temp_file = os.path.join(
                os.getenv("TEMP", "/tmp"),
                f"powerbi_export_{int(time.time())}.csv",
            )

            success = self.powerbi.wait_for_export(
                report_id=self.config["powerbi"]["report_id"],
                export_id=export_id,
                output_file=temp_file,
                max_wait=300,
            )

            if not success:
                logger.error("Export failed")
                return False

            # Step 3: Upload to SharePoint
            logger.info("\n[Step 3] Uploading to SharePoint...")

            # Generate remote filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            remote_file = self.config["sharepoint"]["file_name"].replace(
                "{timestamp}", timestamp
            )

            site_id = self.sharepoint.get_site_id(
                self.config["sharepoint"]["site_url"]
            )

            drive_id = self.sharepoint.get_drive_id(
                site_id,
                self.config["sharepoint"]["library_name"],
            )

            upload_success = self.sharepoint.upload_file(
                site_id=site_id,
                drive_id=drive_id,
                local_file=temp_file,
                remote_name=remote_file,
            )

            # Cleanup
            if os.path.exists(temp_file):
                os.remove(temp_file)
                logger.info("Temporary file cleaned up")

            logger.info("\n" + "=" * 60)
            logger.info("Automation completed successfully!")
            logger.info("=" * 60)

            return upload_success

        except Exception as e:
            logger.error(f"Automation failed: {e}", exc_info=True)
            return False


def load_config(config_file: str = None) -> Dict:
    """Load configuration from environment or file"""
    if config_file is None:
        config_file = os.getenv("CONFIG_FILE", "config.json")

    if not os.path.exists(config_file):
        logger.error(f"Config file not found: {config_file}")
        sys.exit(1)

    with open(config_file, "r") as f:
        return json.load(f)


