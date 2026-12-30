"""Connector for publicly hosted CSV files on approved domains."""

import csv
import io
from urllib.parse import urlparse

import httpx

from insightflow_ai.connectors.base import DatasetConnector, DatasetPreview

ALLOWED_HOSTS = {
    "raw.githubusercontent.com",
    "huggingface.co",
    "www.kaggle.com",
    "data.worldbank.org",
    "api.worldbank.org",
}
MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024
MAX_PREVIEW_ROWS = 5


class PublicCsvConnector(DatasetConnector):
    """Safely preview CSV files hosted by a small allowlist of public providers."""

    connector_type = "public_csv_url"

    async def preview(self, source: str) -> DatasetPreview:
        parsed = urlparse(source)
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise ValueError("Use an HTTPS CSV URL hosted by a supported public provider.")
        if parsed.username or parsed.password or parsed.port:
            raise ValueError("Credentials and custom ports are not allowed in dataset URLs.")

        timeout = httpx.Timeout(15.0, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            async with client.stream("GET", source, headers={"Accept": "text/csv"}) as response:
                if response.status_code != 200:
                    raise ValueError(f"Dataset provider returned HTTP {response.status_code}.")
                content_type = response.headers.get("content-type", "").lower()
                if "text/csv" not in content_type and "application/octet-stream" not in content_type:
                    raise ValueError("The source did not identify itself as a CSV file.")
                chunks: list[bytes] = []
                size = 0
                async for chunk in response.aiter_bytes():
                    size += len(chunk)
                    if size > MAX_DOWNLOAD_BYTES:
                        raise ValueError("CSV preview is limited to 5 MB.")
                    chunks.append(chunk)

        try:
            text = b"".join(chunks).decode("utf-8-sig")
            reader = csv.DictReader(io.StringIO(text))
            if not reader.fieldnames or any(not name for name in reader.fieldnames):
                raise ValueError("CSV must contain a header row with named columns.")
            columns = list(reader.fieldnames)
            rows: list[dict[str, str | None]] = []
            scanned = 0
            for row in reader:
                scanned += 1
                if len(rows) < MAX_PREVIEW_ROWS:
                    rows.append(dict(row))
            return DatasetPreview(
                columns=columns,
                sample_rows=rows,
                row_count_scanned=scanned,
                truncated=scanned > MAX_PREVIEW_ROWS,
            )
        except UnicodeDecodeError as exc:
            raise ValueError("CSV must be UTF-8 encoded.") from exc
