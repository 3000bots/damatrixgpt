import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import logging

logger = logging.getLogger(__name__)


def _today_iso() -> str:
    return datetime.now(timezone.utc).date().isoformat()


class MemoryTimelineService:
    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.meta_dir = self.base_dir / "meta"
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        await asyncio.to_thread(self.base_dir.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(self.meta_dir.mkdir, parents=True, exist_ok=True)
        logger.info("MemoryTimelineService ready. Base dir %s", self.base_dir)

    async def stop(self) -> None:
        logger.info("MemoryTimelineService stopped")

    def _pins_path(self) -> Path:
        return self.meta_dir / "pins.json"

    def _deleted_path(self) -> Path:
        return self.meta_dir / "deleted.json"

    def _load_meta(self, path: Path) -> Dict[str, bool]:
        if not path.exists():
            return {}
        with path.open("r", encoding="utf-8") as handle:
            try:
                return json.load(handle)
            except json.JSONDecodeError:
                logger.warning("Failed to parse %s; resetting", path)
                return {}

    def _save_meta(self, path: Path, data: Dict[str, bool]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)

    def _entry_id(self, date: str, idx: int) -> str:
        return f"{date}:{idx}"

    def _parse_entry_id(self, entry_id: str) -> Tuple[str, int]:
        date_part, index_part = entry_id.split(":", 1)
        return date_part, int(index_part)

    def _timeline_file(self, date: str) -> Path:
        return self.base_dir / f"{date}.jsonl"

    async def list_entries(
        self,
        date: Optional[str] = None,
        offset: int = 0,
        limit: int = 100,
        lane: Optional[str] = None,
        role: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> Dict[str, object]:
        date = date or _today_iso()
        file_path = self._timeline_file(date)
        if not file_path.exists():
            return {"entries": [], "has_more": False}

        pins = await asyncio.to_thread(self._load_meta, self._pins_path())
        deleted = await asyncio.to_thread(self._load_meta, self._deleted_path())

        entries: List[Dict[str, object]] = []
        with file_path.open("r", encoding="utf-8") as handle:
            for idx, line in enumerate(handle):
                entry_id = self._entry_id(date, idx)
                if deleted.get(entry_id):
                    continue
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if lane and payload.get("lane") != lane:
                    continue
                if role and payload.get("role") != role:
                    continue
                tags = []
                if pins.get(entry_id):
                    tags.append("pinned")
                meta = payload.get("meta") or {}
                if tag == "pinned" and "pinned" not in tags:
                    continue
                entry = {
                    "id": entry_id,
                    "timestamp": payload.get("timestamp"),
                    "lane": payload.get("lane"),
                    "role": payload.get("role"),
                    "text": payload.get("text"),
                    "adapter": payload.get("adapter"),
                    "meta": meta,
                    "tags": tags,
                    "pinned": pins.get(entry_id, False),
                }
                entries.append(entry)

        total = len(entries)
        sliced = entries[offset : offset + limit]
        has_more = offset + len(sliced) < total
        return {"entries": sliced, "has_more": has_more}

    async def set_pin(self, entry_id: str, pinned: bool) -> None:
        async with self._lock:
            pins = await asyncio.to_thread(self._load_meta, self._pins_path())
            if pinned:
                pins[entry_id] = True
            else:
                pins.pop(entry_id, None)
            await asyncio.to_thread(self._save_meta, self._pins_path(), pins)

    async def soft_delete(self, entry_id: str, restore: bool = False) -> None:
        async with self._lock:
            deleted = await asyncio.to_thread(self._load_meta, self._deleted_path())
            if restore:
                deleted.pop(entry_id, None)
            else:
                deleted[entry_id] = True
            await asyncio.to_thread(self._save_meta, self._deleted_path(), deleted)
