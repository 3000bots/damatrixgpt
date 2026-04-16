import logging
import os
import json
from typing import Any, Dict

import httpx

from .base import BaseAdapter

logger = logging.getLogger(__name__)


class ElvisAdapter(BaseAdapter):
    """Adapter that talks to the Elvis (evlis-ai) backend tRPC API.

    Currently targets the viral marketing router:
    - generate_campaign -> POST /api/trpc/viral.generateCampaign
    """

    def __init__(self, config: Dict[str, Any] | None = None):
        # NOTE: BaseAdapter.__init__ expects a config dict and calls _validate_config
        self.config = config or {}
        self.base_url: str = self.config.get("base_url", os.getenv("ELVIS_BASE_URL", "http://localhost:3001"))
        # Support either API key or cookie auth (API key preferred)
        self.api_key: str | None = self.config.get("api_key") or os.getenv("ELVIS_API_KEY")
        self.session_cookie: str | None = self.config.get("session_cookie") or os.getenv("ELVIS_SESSION_COOKIE")
        self.timeout: float = float(self.config.get("timeout", 30.0))
        super().__init__(self.config)

    def _validate_config(self) -> None:
        if not isinstance(self.base_url, str) or not self.base_url.startswith("http"):
            raise ValueError(f"Invalid base_url for ElvisAdapter: {self.base_url}")

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "name": "elvis_adapter",
            "description": "Calls the Elvis (evlis-ai) viral marketing API via tRPC.",
            "actions": ["generate_campaign"],
        }

    async def _request(self, json_input: Dict[str, Any]) -> Dict[str, Any]:
        """Call Elvis viral.generateCampaign via tRPC HTTP endpoint.

        Endpoint (Elvis dev server):
          POST {base_url}/api/trpc/viral.generateCampaign?input=<json>

        Where <json> is the JSON-encoded tRPC input object.
        """
        if not self.api_key and not self.session_cookie:
            # Make it very clear what is missing instead of failing mysteriously
            return {
                "status": "error",
                "error": "Set ELVIS_API_KEY (preferred) or ELVIS_SESSION_COOKIE so the Elvis adapter can authenticate.",
            }

        url = f"{self.base_url}/api/trpc/viral.generateCampaign"

        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key
        elif self.session_cookie:
            headers["Cookie"] = self.session_cookie

        logger.info(f"[ElvisAdapter] POST {url} ?input=<payload>")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                # According to tRPC HTTP conventions: POST with ?input= serialized JSON string
                encoded_input = json.dumps(json_input)
                resp = await client.post(url, params={"input": encoded_input}, headers=headers)
            except Exception as e:
                logger.exception("[ElvisAdapter] HTTP request failed: %s", e)
                return {"status": "error", "error": f"HTTP error calling Elvis: {e}"}

        try:
            data = resp.json()
        except Exception:
            data = {"raw_text": resp.text}

        return {
            "status": "success" if 200 <= resp.status_code < 300 else "error",
            "http_status": resp.status_code,
            "raw": data,
        }

    async def execute(
        self,
        request_data: Dict[str, Any],
        session_id: str | None = None,
        **_: Any,
    ) -> Dict[str, Any]:
        """Entry point expected by the orchestration engine.

        Expected request_data shape:
        {
          "action": "generate_campaign",
          "params": {
            "topic": "AI side hustles for tattoo artists",
            "targetAudience": "tattoo artists who want extra income without more hours in the shop",
            "platform": "twitter"  # one of ["twitter", "discord", "telegram", "reddit"]
          }
        }
        """
        action = request_data.get("action")
        params = request_data.get("params") or {}

        if action != "generate_campaign":
            return {"status": "error", "error": f"Unknown action for ElvisAdapter: {action}"}

        topic = params.get("topic")
        target_audience = params.get("targetAudience")
        platform = params.get("platform")

        missing = [
            key
            for key, value in {
                "topic": topic,
                "targetAudience": target_audience,
                "platform": platform,
            }.items()
            if not value
        ]
        if missing:
            return {
                "status": "error",
                "error": f"Missing required params for generate_campaign: {', '.join(missing)}",
            }

        # Map our params into the tRPC input expected by viral.generateCampaign
        trpc_input = {
            "campaignType": f"AI side hustles episode launch: {topic}",
            "targetAudience": target_audience,
            "platform": platform,
        }

        result = await self._request(trpc_input)
        return {
            "status": result.get("status", "error"),
            "action": action,
            "http_status": result.get("http_status"),
            "result": result.get("raw"),
        }
