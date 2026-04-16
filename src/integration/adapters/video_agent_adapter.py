import logging
from typing import Any, Dict
import httpx

from .base import BaseAdapter  # Base adapter class

logger = logging.getLogger(__name__)


class VideoAgentAdapter(BaseAdapter):
    """Adapter that talks to the AI Agent for Video backend running on localhost:4000."""

    def __init__(self, config: Dict[str, Any] | None = None):
        self.config = config or {}
        self.base_url = self.config.get("base_url", "http://localhost:4000")
        self.timeout = self.config.get("timeout", 30.0)

    def _validate_config(self) -> None:
        """Basic config validation to satisfy BaseAdapter."""
        if not isinstance(self.base_url, str) or not self.base_url.startswith("http"):
            raise ValueError(f"Invalid base_url for VideoAgentAdapter: {self.base_url}")

    @property
    def capabilities(self) -> Dict[str, Any]:
        """Describe what this adapter can do."""
        return {
            "name": "video_agent_adapter",
            "description": "Controls the AI Agent for Video backend (agents, collaborations, panels).",
            "actions": [
                "list_agents",
                "register_agents",
                "create_panel",
            ],
        }

    async def _request(self, method: str, path: str, json: Dict | None = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        logger.info(f"[VideoAgentAdapter] {method} {url}")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.request(method, url, json=json)
            resp.raise_for_status()
            return resp.json()

    async def execute(
        self,
        request_data: Dict[str, Any],
        session_id: str | None = None,
        **_: Any,
    ) -> Dict[str, Any]:
        """Entry point expected by the orchestration engine.

        The engine calls adapters with (request_data=..., session_id=...).
        We treat request_data as the payload described below.

        Expected payload shape:

        {
          "action": "list_agents" | "register_agents" | "create_panel",
          "params": { ... }
        }
        """
        payload = request_data or {}
        action = payload.get("action")
        params = payload.get("params") or {}

        if action == "list_agents":
            data = await self._request("GET", "/api/agents")
            return {"status": "success", "action": action, "result": data}

        if action == "register_agents":
            agents = params.get("agents", [])
            registered = []
            for agent in agents:
                body = {
                    "agentId": agent["id"],
                    "name": agent["name"],
                    "gender": agent.get("gender", "unknown"),
                    "country": agent.get("country", "Unknown"),
                    "language": agent.get("language", "English"),
                    "accent": agent.get("accent", "Neutral"),
                }
                res = await self._request("POST", "/api/agents/register", json=body)
                registered.append(res)
            return {"status": "success", "action": action, "result": registered}

        if action == "create_panel":
            topic = params.get("topic", "Untitled Panel")
            agent_ids = params.get("agents", [])
            theme = params.get("theme", "professional")

            body = {
                "name": topic,
                "agents": agent_ids,
                "theme": theme,
            }
            collab = await self._request("POST", "/api/video/collaboration", json=body)
            stats = await self._request("GET", "/api/collaboration/stats")

            return {
                "status": "success",
                "action": action,
                "panel": collab,
                "stats": stats,
            }

        return {
            "status": "error",
            "error": f"Unknown action: {action}",
        }
