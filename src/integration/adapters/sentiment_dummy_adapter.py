# src/integration/adapters/sentiment_dummy_adapter.py

import asyncio
from typing import Any, Dict

from src.integration.adapters.base import BaseAdapter

class SentimentDummyAdapter(BaseAdapter):
    """A simple dummy adapter that pretends to analyze sentiment."""

    def _validate_config(self):
        """Validate dummy configuration."""
        print("SentimentDummyAdapter config validated.")
        pass

    async def execute(self, *args, request_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        """Simulate analyzing sentiment of input text."""
        print(f"SentimentDummyAdapter executing with request: {request_data}")
        input_text = request_data.get("text", "")

        # Simulate some async work
        await asyncio.sleep(0.05)

        # Simple dummy logic
        sentiment = "positive"
        if "negative" in input_text.lower():
            sentiment = "negative"
        elif "neutral" in input_text.lower():
            sentiment = "neutral"

        return {
            "status": "success",
            "result": {"sentiment": sentiment},
            "cost": 0.00005, # Dummy cost
            "latency_ms": 50 # Dummy latency
        }

    @property
    def capabilities(self) -> Dict[str, Any]:
        """Return dummy capabilities."""
        return {
            "modality": ["text"],
            "task": ["analysis", "sentiment"],
            "description": "A simple dummy adapter for sentiment analysis."
        }

