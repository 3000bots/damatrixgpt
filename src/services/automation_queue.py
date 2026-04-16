from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

LANE_FILES = {
    "OPS": "ops_queue.jsonl",
    "BUILD": "ghostgang_queue.jsonl",
    "OPEN": "experiments_queue.jsonl",
    "VOICE": "voice_queue.jsonl",
}

LANE_ACTIONS = {
    "OPS": "Notify Ghostlight/Chango",
    "BUILD": "Queue Ghost Gang/Ghost God task",
    "OPEN": "Add to experiments backlog",
    "VOICE": "Run Ghostlight voice responder",
}

EVENT_DEFAULT_LANES = {
    "ghostbucks_alert": "OPS",
    "task_stall": "BUILD",
    "mode_request": "OPEN",
    "voice_prompt": "VOICE",
}


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class DispatchResult:
    lane: str
    queue_path: Path
    record: Dict[str, Any]


class AutomationQueueWriter:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.lane_paths = {
            lane: self.root / filename
            for lane, filename in LANE_FILES.items()
        }

    def _append_record(self, path: Path, record: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    async def enqueue(self, lane: str, record: Dict[str, Any]) -> DispatchResult:
        normalized_lane = lane.upper()
        path = self.lane_paths.get(normalized_lane)
        if not path:
            raise ValueError(f"Unknown automation lane '{lane}'")
        record = {
            **record,
            "lane": normalized_lane,
            "action": LANE_ACTIONS.get(normalized_lane, "Unknown action"),
            "timestamp": record.get("timestamp") or _utc_timestamp(),
        }
        await asyncio.to_thread(self._append_record, path, record)
        return DispatchResult(lane=normalized_lane, queue_path=path, record=record)

    async def dispatch_event(
        self,
        *,
        event_type: str,
        message: str,
        lane: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
        source: Optional[str] = None,
        prompt: Optional[str] = None,
    ) -> DispatchResult:
        target_lane = (lane or EVENT_DEFAULT_LANES.get(event_type) or "OPS").upper()
        record: Dict[str, Any] = {
            "event_type": event_type,
            "message": message,
            "meta": meta or {},
            "source": source or "ghost_trigger",
        }
        if prompt:
            record["prompt"] = prompt
        return await self.enqueue(target_lane, record)

    def status(self) -> Dict[str, Any]:
        details: Dict[str, Any] = {}
        for lane, path in self.lane_paths.items():
            if path.exists():
                details[lane] = {
                    "queue_path": str(path),
                    "size_bytes": path.stat().st_size,
                }
            else:
                details[lane] = {
                    "queue_path": str(path),
                    "size_bytes": 0,
                }
        return details
