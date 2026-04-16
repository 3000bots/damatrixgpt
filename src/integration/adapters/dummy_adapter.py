"""
Module defining the DummyAdapter for testing.
"""

import asyncio
import logging
from typing import Dict, Any, Union # Import Union

from .base import BaseAdapter

logger = logging.getLogger(__name__)

class DummyAdapter(BaseAdapter):
    """
    A simple dummy adapter for testing purposes.
    It echoes the prompt or a default message after a short delay.
    Now handles request_data being a string or a dict.
    Includes implementations for abstract methods.
    """
    def __init__(self, config: Dict[str, Any]):
        # Set name before calling super().__init__ which calls _validate_config
        self.name = "DummyAdapter"
        super().__init__(config)
        self.delay = config.get("delay", 1) # Simulate work

    def _validate_config(self):
        """Validate the configuration (dummy implementation)."""
        # No specific config needed for this dummy adapter
        logger.info(f"{self.name} config validated.")
        pass

    @property
    def capabilities(self) -> Dict[str, Any]:
        """Return metadata about the adapter's capabilities (dummy implementation)."""
        return {
            "name": self.name,
            "type": "dummy",
            "description": "Echoes input after a delay.",
            "input_types": ["text", "dict"],
            "output_types": ["text"]
        }

    async def execute(self, request_data: Union[Dict[str, Any], str], session_id: str, **kwargs) -> Dict[str, Any]:
        """
        Simulates processing a request.
        Handles request_data as either a dictionary (extracts 'prompt') or a string.
        """
        print(f"DummyAdapter received kwargs: {kwargs}") # Debug print
        print(f"DummyAdapter executing with request_data: {request_data}") # Debug print

        # Handle both dict and str input for request_data
        if isinstance(request_data, dict):
            prompt = request_data.get("prompt", "No prompt provided in dict")
        elif isinstance(request_data, str):
            prompt = request_data # Treat the string directly as the prompt
        else:
            prompt = "Invalid request_data type"
            logger.warning(f"DummyAdapter received unexpected request_data type: {type(request_data)}")

        logger.info(f"{self.name} executing for session {session_id} with prompt: 	{prompt[:50]}...	")
        await asyncio.sleep(self.delay) # Simulate processing time

        response_text = f"Dummy response to: 	{prompt}	"
        logger.info(f"{self.name} finished execution for session {session_id}")

        # Return in the expected format
        return {
            "status": "success",
            "result": {"text": response_text}, # Standardize result structure
            "adapter_used": self.name,
            "cost": 0.0, # Dummy cost
            "latency_ms": self.delay * 1000 # Dummy latency
        }

    async def health_check(self) -> bool:
        """Dummy health check."""
        return True

