import asyncio
import json
import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import logging

logger = logging.getLogger(__name__)


@dataclass
class VaultStats:
    retention_days: int
    current_file: Path
    entries_today: int
    current_file_size: int
    vault_dir_size: float
    archive_dir_size: float
    last_rotation: Optional[str]


class VaultWriterService:
    def __init__(self, base_dir: Path, retention_days: int = 14):
        self.base_dir = Path(base_dir)
        self.archive_dir = self.base_dir / "archive"
        self.retention_days = retention_days
        self._lock = asyncio.Lock()
        self._last_rotation = None  # ISO timestamp
        self._current_day = datetime.now(timezone.utc).date()
        self._entries_today = 0

    async def start(self) -> None:
        await asyncio.to_thread(self.base_dir.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(self.archive_dir.mkdir, parents=True, exist_ok=True)
        logger.info("VaultWriterService started. Base dir %s", self.base_dir)

    async def stop(self) -> None:
        logger.info("VaultWriterService stopped.")

    def _current_file_path(self) -> Path:
        today = datetime.now(timezone.utc).date()
        if today != self._current_day:
            self._current_day = today
            self._entries_today = 0
        return self.base_dir / f"{today.isoformat()}.jsonl"

    async def write_entries(self, lane: str, entries: Sequence[Dict]) -> None:
        if not entries:
            return

        timestamp = datetime.now(timezone.utc).isoformat()
        lines = []
        for entry in entries:
            record = {
                "timestamp": entry.get("timestamp") or timestamp,
                "lane": lane,
                "role": entry.get("role", "assistant"),
                "text": entry.get("text", ""),
                "adapter": entry.get("adapter"),
                "meta": entry.get("meta"),
            }
            lines.append(json.dumps(record, ensure_ascii=False))

        async with self._lock:
            path = self._current_file_path()
            await asyncio.to_thread(self._append_lines, path, lines)
            self._entries_today += len(lines)

        await self._rotate_if_needed()

    def _append_lines(self, path: Path, lines: List[str]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            for line in lines:
                handle.write(line + "\n")

    async def _rotate_if_needed(self) -> None:
        cutoff_date = datetime.now(timezone.utc).date() - timedelta(days=self.retention_days)
        files = await asyncio.to_thread(lambda: list(self.base_dir.glob("*.jsonl")))
        for file_path in files:
            try:
                file_date = datetime.fromisoformat(file_path.stem).date()
            except ValueError:
                continue
            if file_date <= cutoff_date:
                target_dir = self.archive_dir / str(file_date.year) / f"{file_date.month:02d}"
                await asyncio.to_thread(target_dir.mkdir, True, True)
                target_path = target_dir / file_path.name
                await asyncio.to_thread(shutil.move, str(file_path), str(target_path))
                self._last_rotation = datetime.now(timezone.utc).isoformat()
                logger.info("Rotated vault file %s -> %s", file_path, target_path)

    def status(self) -> VaultStats:
        current_file = self._current_file_path()
        current_size = current_file.stat().st_size if current_file.exists() else 0
        return VaultStats(
            retention_days=self.retention_days,
            current_file=current_file,
            entries_today=self._entries_today,
            current_file_size=current_size,
            vault_dir_size=self._dir_size(self.base_dir),
            archive_dir_size=self._dir_size(self.archive_dir),
            last_rotation=self._last_rotation,
        )

    def _dir_size(self, directory: Path) -> float:
        if not directory.exists():
            return 0.0
        total = 0
        for path in directory.rglob("*"):
            if path.is_file():
                total += path.stat().st_size
        return total / (1024 ** 3)  # GB
