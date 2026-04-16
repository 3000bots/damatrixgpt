import logging
from typing import Any, Dict

import httpx

from .base import BaseAdapter

logger = logging.getLogger(__name__)


class AlienBotAdapter(BaseAdapter):
    """Adapter that talks to the AlienBotAI backend running on localhost:3000.

    Currently supports:
    - create_subscription: creates a Square subscription via the /create-subscription endpoint.
    """

    def __init__(self, config: Dict[str, Any] | None = None):
        self.config = config or {}
        self.base_url = self.config.get("base_url", "http://localhost:3000")
        self.timeout = self.config.get("timeout", 30.0)

    def _validate_config(self) -> None:
        if not isinstance(self.base_url, str) or not self.base_url.startswith("http"):
            raise ValueError(f"Invalid base_url for AlienBotAdapter: {self.base_url}")

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "name": "alienbot_adapter",
            "description": "Controls the AlienBotAI backend (Square subscription creation).",
            "actions": ["create_subscription"],
        }

    async def _request(self, method: str, path: str, json_data: Dict | None = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        logger.info(f"[AlienBotAdapter] {method} {url}")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.request(method, url, json=json_data)
            # Do not raise for status; we want to surface Square errors as JSON
            try:
                data = resp.json()
            except Exception:
                data = {"raw_text": resp.text}
            return {"status_code": resp.status_code, "data": data}

    async def execute(
        self,
        request_data: Dict[str, Any],
        session_id: str | None = None,
        **_: Any,
    ) -> Dict[str, Any]:
        """Entry point expected by the orchestration engine.

        Expected request_data shape:
        {
          "action": "create_subscription",
          "params": {
            "sourceId": "...",        # Square payment token from frontend
            "planId": "...",          # Square Catalog plan ID
            "customerEmail": "..."    # Customer email address
          }
        }
        """
        action = request_data.get("action")
        params = request_data.get("params") or {}

        if action == "create_subscription":
            missing = [
                key
                for key in ["sourceId", "planId", "customerEmail"]
                if not params.get(key)
            ]
            if missing:
                return {
                    "status": "error",
                    "error": f"Missing required params for create_subscription: {', '.join(missing)}",
                }

            payload = {
                "sourceId": params["sourceId"],
                "planId": params["planId"],
                "customerEmail": params["customerEmail"],
            }
            result = await self._request("POST", "/create-subscription", json_data=payload)
            return {
                "status": "success" if 200 <= result["status_code"] < 300 else "error",
                "action": action,
                "http_status": result["status_code"],
                "result": result["data"],
            }

        return {
            "status": "error",
            "error": f"Unknown action: {action}",
        }
