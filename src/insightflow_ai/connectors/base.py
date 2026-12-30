"""Contracts shared by dataset connectors."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class DatasetPreview:
    """Small, bounded preview returned after inspecting a dataset source."""

    columns: list[str]
    sample_rows: list[dict[str, Any]]
    row_count_scanned: int
    truncated: bool


class DatasetConnector(ABC):
    """Common interface implemented by supported dataset source adapters."""

    connector_type: str

    @abstractmethod
    async def preview(self, source: str) -> DatasetPreview:
        """Inspect a source and return a bounded preview without importing it."""
        raise NotImplementedError
