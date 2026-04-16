import logging
import os
from typing import Any, Dict, Optional

import httpx

from .base import BaseAdapter

logger = logging.getLogger(__name__)


class ThreeThousandBotsAdapter(BaseAdapter):
    """Adapter for talking to the 3000BOTS Flask API (business/SEO brain)."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.base_url: str = self.config.get(
            "base_url", os.getenv("THREE_THOUSAND_BOTS_URL", "http://localhost:8090")
        )
        self.timeout: float = float(self.config.get("timeout", 20.0))
        super().__init__(self.config)

    def _validate_config(self) -> None:
        if not isinstance(self.base_url, str) or not self.base_url.startswith("http"):
            raise ValueError(f"Invalid base_url for ThreeThousandBotsAdapter: {self.base_url}")

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "name": "three_thousand_bots_adapter",
            "description": "Fetches insights from the 3000BOTS business/SEO brain.",
            "actions": [
                "metrics",
                "agent_status",
                "demo_think",
                "demo_seo",
                "proposals",
                "activities",
                "create_proposal",
                "vote",
            ],
        }

    async def _request(
        self, method: str, path: str, *, json_payload: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        url = f"{self.base_url.rstrip('/')}{path}"
        logger.info("[ThreeThousandBotsAdapter] %s %s", method, url)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.request(method, url, json=json_payload)
        status = "success" if resp.status_code < 400 else "error"
        try:
            data = resp.json()
        except Exception:
            data = {"raw_text": resp.text}
        return {
            "status": status,
            "http_status": resp.status_code,
            "data": data,
        }

    async def execute(
        self,
        request_data: Dict[str, Any],
        session_id: Optional[str] = None,
        **_: Any,
    ) -> Dict[str, Any]:
        action = (request_data or {}).get("action")
        params = request_data.get("params") if request_data else None

        if action == "metrics":
            return await self._request("GET", "/api/metrics")
        if action == "agent_status":
            return await self._request("GET", "/api/agent_status")
        if action == "demo_think":
            return await self._request("GET", "/api/demo_think")
        if action == "demo_seo":
            return await self._request("GET", "/api/demo_seo")
        if action == "proposals":
            return await self._request("GET", "/api/proposals")
        if action == "activities":
            return await self._request("GET", "/api/activities")
        if action == "create_proposal":
            payload = params or {}
            return await self._request("POST", "/api/create_proposal", json_payload=payload)
        if action == "vote":
            payload = params or {}
            return await self._request("POST", "/api/vote", json_payload=payload)

        return {
            "status": "error",
            "error": f"Unknown action for ThreeThousandBotsAdapter: {action}",
        }
