# src/integration/adapters/base.py

from abc import ABC, abstractmethod
from typing import Any, Dict

class BaseAdapter(ABC):
    """Abstract base class for all AI model/tool adapters."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize the adapter with its specific configuration."""
        self.config = config
        self._validate_config()

    @abstractmethod
    def _validate_config(self):
        """Validate the configuration required for this adapter."""
        pass

    @abstractmethod
    async def execute(self, *, request_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """
        Execute the AI model/tool with the given request data.

        Args:
            request_data: Data specific to the request (e.g., prompt, parameters).
            **kwargs: Additional context or parameters for execution.

        Returns:
            A dictionary containing the standardized result, status, and metadata.
            Example: {"status": "success", "result": ..., "cost": 0.01, "latency_ms": 500}
        """
        pass

    @property
    @abstractmethod
    def capabilities(self) -> Dict[str, Any]:
        """Return metadata about the adapter's capabilities."""
        pass

