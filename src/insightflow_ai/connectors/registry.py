"""Registry of supported dataset connector adapters."""

from insightflow_ai.connectors.base import DatasetConnector
from insightflow_ai.connectors.csv_url import PublicCsvConnector


class ConnectorRegistry:
    """Resolve connector adapters by their stable public type identifier."""

    def __init__(self) -> None:
        self._connectors: dict[str, DatasetConnector] = {
            PublicCsvConnector.connector_type: PublicCsvConnector(),
        }

    def get(self, connector_type: str) -> DatasetConnector:
        try:
            return self._connectors[connector_type]
        except KeyError as exc:
            raise ValueError(f"Unsupported connector type: {connector_type}") from exc

    def list_types(self) -> list[str]:
        return sorted(self._connectors)


connector_registry = ConnectorRegistry()
