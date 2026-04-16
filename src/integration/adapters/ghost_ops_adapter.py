# src/integration/adapters/ghost_ops_adapter.py
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any, Dict

from .base import BaseAdapter


class GhostOpsAdapter(BaseAdapter):
    """Adapter that triggers local Ghostlight ops scripts."""

    def _validate_config(self) -> None:
        script = self.config.get("script")
        if script is None:
            script = "scripts/ops/ghostlight_ops.py"
            self.config["script"] = script
        script_path = Path(script)
        if not script_path.exists():
            raise ValueError(f"GhostOpsAdapter script not found: {script_path}")
        self.config["script_path"] = script_path.resolve()
        self.config["workspace_root"] = script_path.resolve().parents[2]

    async def execute(self, *, request_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        task = request_data.get("task", "full_run")
        dry_run = request_data.get("dry_run", False)
        script_path: Path = self.config["script_path"]
        workspace_root: Path = self.config["workspace_root"]
        cmd = ["python3", str(script_path), task]
        if dry_run:
            cmd.append("--dry-run")

        start = time.perf_counter()
        proc = subprocess.run(cmd, capture_output=True, text=True, cwd=workspace_root)
        latency_ms = (time.perf_counter() - start) * 1000

        payload = {
            "command": " ".join(cmd),
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "latency_ms": latency_ms,
            "task": task,
            "dry_run": dry_run,
        }
        if proc.returncode != 0:
            return {
                "status": "error",
                "error": payload,
                "latency_ms": latency_ms,
            }
        return {
            "status": "success",
            "result": payload,
            "latency_ms": latency_ms,
        }

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "name": "GhostOpsAdapter",
            "description": "Runs local ghostlight_ops tasks (inventory, registry, caretakers).",
            "tasks": ["inventory", "hub_sync", "registry", "caretaker", "full_run"],
        }
