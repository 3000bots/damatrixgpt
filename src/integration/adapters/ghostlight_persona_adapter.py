"""Ghostlight persona adapter for local, rule-based replies."""

import asyncio
import logging
from typing import Any, Dict, Union

from .base import BaseAdapter

logger = logging.getLogger(__name__)


class GhostlightPersonaAdapter(BaseAdapter):
    """Simple adapter that crafts first-person Ghostlight replies without external APIs."""

    def __init__(self, config: Dict[str, Any] | None = None):
        self.name = "GhostlightPersonaAdapter"
        super().__init__(config or {})
        self.delay = (config or {}).get("delay", 0.4)

    def _validate_config(self):
        logger.info("%s config validated (rule-based persona)", self.name)

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "type": "persona_rule",
            "description": "Generates concise Ghostlight replies using local heuristics.",
            "input_types": ["text", "dict"],
            "output_types": ["text"],
        }

    async def execute(
        self,
        request_data: Union[Dict[str, Any], str],
        session_id: str,
        **_: Any,
    ) -> Dict[str, Any]:
        prompt = self._extract_prompt(request_data)
        user_prompt = self._extract_user_prompt(prompt)
        logger.info("%s responding to session %s", self.name, session_id)
        await asyncio.sleep(self.delay)

        reply = self._compose_reply(user_prompt)
        return {
            "status": "success",
            "result": {
                "text": reply,
                "persona": "Ghostlight",
            },
            "adapter_used": self.name,
            "latency_ms": int(self.delay * 1000),
        }

    def _extract_prompt(self, request_data: Union[Dict[str, Any], str]) -> str:
        if isinstance(request_data, dict):
            return str(request_data.get("prompt", ""))
        return str(request_data)

    def _extract_user_prompt(self, prompt: str) -> str:
        if "--- USER PROMPT ---" in prompt:
            tail = prompt.split("--- USER PROMPT ---", 1)[1]
            if "--- INSTRUCTIONS ---" in tail:
                tail = tail.split("--- INSTRUCTIONS ---", 1)[0]
            return tail.strip()
        return prompt.strip()

    def _compose_reply(self, user_prompt: str) -> str:
        cleaned = user_prompt.strip() or "(no prompt provided)"
        suggestions = [
            "I’ll log it and keep the council focused.",
            "Next move is to document it in the vault and sync the lanes.",
            "I’ll watch the adapters and ping you if anything drifts.",
            "Let me mirror this into the Damatrix memory timeline now.",
            "We can route this through Lane 2 once you give the signal.",
        ]
        suffix = suggestions[hash(cleaned) % len(suggestions)]
        return (
            "Chango, I heard you: "
            f"{cleaned} "
            f"{suffix}"
        )
