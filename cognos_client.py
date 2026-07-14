"""
STLCC Cognos API Client

A reusable client for interacting with the IBM Cognos Analytics REST API.
Handles authentication, session management, and common API operations.
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

import requests
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

logger = logging.getLogger(__name__)


class CognosAPIError(Exception):
    """Custom exception for Cognos API errors."""

    def __init__(self, message: str, status_code: int = None, response_body: str = None):
        self.status_code = status_code
        self.response_body = response_body
        super().__init__(message)


class CognosClient:
    """
    Client for the IBM Cognos Analytics REST API.

    Handles API key authentication and provides methods for common operations
    like listing reports, running reports, and downloading output.

    Usage:
        client = CognosClient()
        client.login()
        reports = client.list_reports()
        client.logout()
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        namespace: Optional[str] = None,
        timeout: int = None,
    ):
        self.api_key = api_key or os.getenv("COGNOS_API_KEY")
        self.base_url = (base_url or os.getenv("COGNOS_BASE_URL", "")).rstrip("/")
        self.namespace = namespace or os.getenv("COGNOS_NAMESPACE", "")
        self.timeout = timeout or int(os.getenv("COGNOS_TIMEOUT", "30"))

        if not self.api_key:
            raise CognosAPIError(
                "No API key provided. Set COGNOS_API_KEY in your .env file "
                "or pass api_key to the constructor."
            )
        if not self.base_url:
            raise CognosAPIError(
                "No base URL provided. Set COGNOS_BASE_URL in your .env file "
                "or pass base_url to the constructor."
            )

        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json",
        })
        self._authenticated = False

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def login(self) -> dict:
        """
        Authenticate with the Cognos API using the API key.

        IBM Cognos Analytics typically uses one of these auth flows:
          1. POST /session with API key credentials
          2. PUT /session with CAMAPILoginRequest XML/JSON

        This method attempts the most common JSON approach first.
        You may need to adjust the payload structure to match your
        institution's Cognos configuration.

        Returns:
            dict: Session info from the API response.
        """
        url = f"{self.base_url}/session"

        # --- Attempt 1: JSON credentials payload ---
        payload = {
            "parameters": [
                {"name": "CAMAPILoginKey", "value": self.api_key},
            ]
        }

        # If a namespace is configured, include it
        if self.namespace:
            payload["parameters"].append(
                {"name": "CAMNamespace", "value": self.namespace}
            )

        logger.info("Attempting login to %s", url)

        try:
            resp = self.session.put(url, json=payload, timeout=self.timeout)
            resp.raise_for_status()
        except requests.exceptions.ConnectionError as exc:
            raise CognosAPIError(
                f"Could not connect to {self.base_url}. "
                "Verify the URL is correct and the server is reachable."
            ) from exc
        except requests.exceptions.HTTPError as exc:
            raise CognosAPIError(
                f"Login failed (HTTP {resp.status_code}): {resp.text}",
                status_code=resp.status_code,
                response_body=resp.text,
            ) from exc

        self._authenticated = True
        logger.info("Login successful.")
        return resp.json() if resp.text else {}

    def logout(self) -> None:
        """End the authenticated session."""
        if not self._authenticated:
            return
        try:
            self.session.delete(
                f"{self.base_url}/session", timeout=self.timeout
            )
        except requests.exceptions.RequestException:
            logger.warning("Logout request failed; session may have already expired.")
        finally:
            self._authenticated = False
            logger.info("Logged out.")

    # ------------------------------------------------------------------
    # API Exploration & Health
    # ------------------------------------------------------------------

    def test_connection(self) -> dict:
        """
        Test basic connectivity to the Cognos server.
        Tries GET on the base URL and returns status info.

        Returns:
            dict: Connection test results.
        """
        results = {
            "base_url": self.base_url,
            "timestamp": datetime.now().isoformat(),
            "reachable": False,
            "status_code": None,
            "server_info": None,
            "error": None,
        }

        try:
            resp = self.session.get(self.base_url, timeout=self.timeout)
            results["reachable"] = True
            results["status_code"] = resp.status_code
            try:
                results["server_info"] = resp.json()
            except ValueError:
                results["server_info"] = resp.text[:500]
        except requests.exceptions.ConnectionError as exc:
            results["error"] = f"Connection failed: {exc}"
        except requests.exceptions.Timeout:
            results["error"] = f"Request timed out after {self.timeout}s"
        except requests.exceptions.RequestException as exc:
            results["error"] = f"Request error: {exc}"

        return results

    # ------------------------------------------------------------------
    # Content & Reports
    # ------------------------------------------------------------------

    def list_content(self, path: str = "/content", params: dict = None) -> dict:
        """
        List content items (folders, reports, etc.) at the given path.

        Args:
            path: API path relative to base URL (default: /content).
            params: Optional query parameters.

        Returns:
            dict: API response with content items.
        """
        self._require_auth()
        url = f"{self.base_url}{path}"
        resp = self._get(url, params=params)
        return resp.json()

    def list_reports(self, folder_id: str = None) -> dict:
        """
        List available reports, optionally filtered to a specific folder.

        Args:
            folder_id: Optional folder store ID to scope the listing.

        Returns:
            dict: API response with report items.
        """
        self._require_auth()
        params = {"type": "report"}
        if folder_id:
            params["parent"] = folder_id
        return self.list_content(params=params)

    def get_report_details(self, report_id: str) -> dict:
        """
        Get metadata/details for a specific report.

        Args:
            report_id: The store ID of the report.

        Returns:
            dict: Report metadata.
        """
        self._require_auth()
        url = f"{self.base_url}/content/{report_id}"
        resp = self._get(url)
        return resp.json()

    def run_report(
        self,
        report_id: str,
        output_format: str = "CSV",
        parameters: dict = None,
    ) -> bytes:
        """
        Execute a report and return the output.

        Args:
            report_id: The store ID of the report to run.
            output_format: Desired output format (CSV, PDF, XLSX, XML, HTML).
            parameters: Optional report prompt parameters.

        Returns:
            bytes: Raw report output data.
        """
        self._require_auth()
        url = f"{self.base_url}/reports/{report_id}/output"

        payload = {"format": output_format}
        if parameters:
            payload["parameters"] = parameters

        resp = self._post(url, json_data=payload)
        return resp.content

    def download_report(
        self,
        report_id: str,
        output_format: str = "CSV",
        output_dir: str = "downloads",
        filename: str = None,
        parameters: dict = None,
    ) -> Path:
        """
        Run a report and save the output to a file.

        Args:
            report_id: The store ID of the report.
            output_format: Desired output format.
            output_dir: Directory to save the file in.
            filename: Custom filename (auto-generated if not provided).
            parameters: Optional report prompt parameters.

        Returns:
            Path: Path to the downloaded file.
        """
        data = self.run_report(report_id, output_format, parameters)

        ext_map = {
            "CSV": ".csv",
            "PDF": ".pdf",
            "XLSX": ".xlsx",
            "XML": ".xml",
            "HTML": ".html",
        }
        ext = ext_map.get(output_format.upper(), ".dat")

        if not filename:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"report_{report_id[:8]}_{ts}{ext}"

        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        file_path = out_path / filename

        file_path.write_bytes(data)
        logger.info("Report saved to %s (%d bytes)", file_path, len(data))
        return file_path

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _require_auth(self):
        if not self._authenticated:
            raise CognosAPIError(
                "Not authenticated. Call client.login() first."
            )

    def _get(self, url: str, params: dict = None) -> requests.Response:
        try:
            resp = self.session.get(url, params=params, timeout=self.timeout)
            resp.raise_for_status()
            return resp
        except requests.exceptions.HTTPError as exc:
            raise CognosAPIError(
                f"GET {url} failed (HTTP {resp.status_code}): {resp.text}",
                status_code=resp.status_code,
                response_body=resp.text,
            ) from exc

    def _post(self, url: str, json_data: dict = None) -> requests.Response:
        try:
            resp = self.session.post(url, json=json_data, timeout=self.timeout)
            resp.raise_for_status()
            return resp
        except requests.exceptions.HTTPError as exc:
            raise CognosAPIError(
                f"POST {url} failed (HTTP {resp.status_code}): {resp.text}",
                status_code=resp.status_code,
                response_body=resp.text,
            ) from exc

    # ------------------------------------------------------------------
    # Context manager support
    # ------------------------------------------------------------------

    def __enter__(self):
        self.login()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logout()
        return False
