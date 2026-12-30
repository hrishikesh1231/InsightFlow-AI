"""Connector for publicly hosted CSV files on approved domains."""

import csv
import io
from typing import Any
from urllib.parse import urlparse

import httpx

from insightflow_ai.connectors.base import DatasetConnector, DatasetPreview

ALLOWED_HOSTS = {"raw.githubusercontent.com", "huggingface.co", "www.kaggle.com", "data.worldbank.org", "api.worldbank.org"}
MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 20_000
MAX_PREVIEW_ROWS = 5


class PublicCsvConnector(DatasetConnector):
    """Safely preview and import CSV files from approved public providers."""

    connector_type = "public_csv_url"

    async def _download(self, source: str) -> str:
        parsed = urlparse(source)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise ValueError("Use an HTTPS CSV URL hosted by a supported public provider.")
        if parsed.username or parsed.password or parsed.port:
            raise ValueError("Credentials and custom ports are not allowed in dataset URLs.")
        timeout = httpx.Timeout(20.0, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            async with client.stream("GET", source, headers={"Accept": "text/csv"}) as response:
                if response.status_code != 200:
                    raise ValueError(f"Dataset provider returned HTTP {response.status_code}.")
                content_type = response.headers.get("content-type", "").lower()
                accepted = ("text/csv", "application/octet-stream")
                if parsed.hostname == "raw.githubusercontent.com":
                    accepted = (*accepted, "text/plain")
                if not any(value in content_type for value in accepted):
                    raise ValueError("The source did not identify itself as a CSV file.")
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_DOWNLOAD_BYTES:
                        raise ValueError("CSV download is limited to 5 MB.")
                    chunks.append(chunk)
        try:
            return b"".join(chunks).decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("CSV must be UTF-8 encoded.") from exc

    @staticmethod
    def _read_rows(content: str) -> tuple[list[str], list[dict[str, Any]]]:
        reader = csv.DictReader(io.StringIO(content))
        if not reader.fieldnames or any(not name or not name.strip() for name in reader.fieldnames):
            raise ValueError("CSV must contain a header row with named columns.")
        columns = [name.strip() for name in reader.fieldnames]
        if len({name.casefold() for name in columns}) != len(columns):
            raise ValueError("CSV column names must be unique, ignoring letter case.")
        if len(columns) > 100:
            raise ValueError("CSV files are limited to 100 columns.")
        rows: list[dict[str, Any]] = []
        for row in reader:
            if len(rows) >= MAX_IMPORT_ROWS:
                raise ValueError(f"CSV imports are limited to {MAX_IMPORT_ROWS} rows.")
            rows.append({columns[index]: value for index, value in enumerate(row.values())})
        return columns, rows

    async def load(self, source: str) -> tuple[list[str], list[dict[str, Any]]]:
        """Download and parse a bounded CSV for importing."""
        return self._read_rows(await self._download(source))

    async def preview(self, source: str) -> DatasetPreview:
        """Inspect a source and return a bounded preview."""
        columns, rows = await self.load(source)
        return DatasetPreview(columns, rows[:MAX_PREVIEW_ROWS], len(rows), len(rows) > MAX_PREVIEW_ROWS)
