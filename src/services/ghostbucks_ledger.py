import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import logging

logger = logging.getLogger(__name__)


@dataclass
class GhostbucksEntry:
  timestamp: str
  lane: str
  adapter: str
  data: Dict[str, Any]


class GhostbucksLedger:
  def __init__(self, ledger_path: Path):
    self.ledger_path = ledger_path
    self._lock = asyncio.Lock()

  async def start(self) -> None:
    await asyncio.to_thread(self.ledger_path.parent.mkdir, parents=True, exist_ok=True)
    logger.info("Ghostbucks ledger ready at %s", self.ledger_path)

  async def stop(self) -> None:
    logger.info("Ghostbucks ledger stopped")

  async def log(self, lane: str, adapter: str, payload: Dict[str, Any]) -> None:
    entry = GhostbucksEntry(
      timestamp=datetime.now(timezone.utc).isoformat(),
      lane=lane,
      adapter=adapter,
      data=payload,
    )
    async with self._lock:
      await asyncio.to_thread(self._append, entry)

  def _append(self, entry: GhostbucksEntry) -> None:
    self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with self.ledger_path.open("a", encoding="utf-8") as handle:
      handle.write(json.dumps(entry.__dict__, ensure_ascii=False) + "\n")
