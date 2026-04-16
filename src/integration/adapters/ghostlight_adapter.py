# src/integration/adapters/ghostlight_adapter.py

import datetime
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict

from .base import BaseAdapter


class GhostlightAdapter(BaseAdapter):
    """Local persona + memory adapter so Ghostlight can live inside DamatrixGPT."""

    _PASSPHRASE_HASH = "e26f7272b08a6d3f3bf0941e7a96b9082048a4ff94f5a528d9445cfe65a866d0"

    def _validate_config(self):
        base_path = Path(self.config.get("workspace_root") or Path(__file__).resolve().parents[4])
        self.persona_dir = Path(
            self.config.get("persona_dir") or base_path / "damatrix-lab" / "ghostlight"
        )
        self.sealed_dir = Path(
            self.config.get("sealed_dir") or base_path / "damatrix-lab" / "sealed" / "ghostlight"
        )
        self.memory_dir = Path(
            self.config.get("memory_dir") or base_path / "damatrix-lab" / "memory"
        )
        self.dev_unlock = os.getenv("GHOSTLIGHT_DEV_UNLOCK", "1") == "1"

        self.persona_dir.mkdir(parents=True, exist_ok=True)
        self.sealed_dir.mkdir(parents=True, exist_ok=True)
        self.memory_dir.mkdir(parents=True, exist_ok=True)

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "persona_dir": str(self.persona_dir),
            "sealed_dir": str(self.sealed_dir),
            "memory_dir": str(self.memory_dir),
            "supports": [
                "status",
                "read_persona",
                "read_memory",
                "write_memory",
                "log_transcript",
            ],
        }

    async def execute(self, *, request_data: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        action = (request_data.get("action") or "status").lower()

        if action == "status":
            return {
                "status": "ready",
                "persona_files": [p.name for p in self.persona_dir.glob("*.md")],
                "memory_entries": len(list(self.memory_dir.glob("*.md"))),
            }

        if action == "verify_passphrase":
            self._verify_passphrase(request_data.get("passphrase"))
            return {"status": "success"}

        self._verify_passphrase(request_data.get("passphrase"))

        if action == "read_persona":
            filename = request_data.get("filename")
            if not filename:
                raise ValueError("filename is required")
            target = self.persona_dir / filename
            return {"status": "success", "content": target.read_text()}

        if action == "read_memory":
            filename = request_data.get("filename")
            if not filename:
                raise ValueError("filename is required")
            target = self.memory_dir / filename
            return {"status": "success", "content": target.read_text()}

        if action == "write_memory":
            filename = request_data.get("filename")
            content = request_data.get("content")
            if not filename or content is None:
                raise ValueError("filename and content are required")
            target = self.memory_dir / filename
            target.write_text(content)
            return {"status": "success", "written": filename}

        if action == "log_transcript":
            entry = request_data.get("entry")
            if not entry:
                raise ValueError("entry is required")
            log_file = self.sealed_dir / "console.log"
            timestamp = datetime.datetime.utcnow().isoformat()
            payload = {"ts": timestamp, "entry": entry}
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(payload) + "\n")
            return {"status": "success", "logged": True}

        if action == "chat_context":
            memory_window = int(request_data.get("memory_window") or 5)
            context = self._build_chat_context(memory_window)
            return {"status": "success", "context": context}

        raise ValueError(f"Unknown action: {action}")

    def _verify_passphrase(self, supplied: str):
        if self.dev_unlock:
            return
        if not supplied:
            raise ValueError("passphrase required")
        supplied_hash = hashlib.sha256(supplied.strip().encode()).hexdigest()
        if supplied_hash != self._PASSPHRASE_HASH:
            raise ValueError("invalid passphrase")

    def _build_chat_context(self, memory_window: int) -> str:
        persona_chunks = []
        for file in sorted(self.persona_dir.glob("*.md")):
            try:
                persona_chunks.append(f"# Persona: {file.name}\n{file.read_text().strip()}\n")
            except Exception:
                continue

        memory_files = sorted(self.memory_dir.glob("*.md"))
        memory_chunks = []
        if memory_files:
            window = max(1, memory_window)
            for file in memory_files[-window:]:
                try:
                    memory_chunks.append(f"# Memory: {file.name}\n{file.read_text().strip()}\n")
                except Exception:
                    continue

        sections = persona_chunks + memory_chunks
        return "\n".join(sections) if sections else "(no persona or memory context available)"

