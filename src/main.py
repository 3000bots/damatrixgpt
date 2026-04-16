# src/main.py

import logging
import logging.config
import os
import json
from datetime import datetime
from collections import deque
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
import uuid
from contextlib import asynccontextmanager # Added for lifespan management

import importlib # Added for dynamic adapter loading
from .integration.manager import IntegrationManager
from .orchestration.engine import OrchestrationEngine
from .context.manager import ContextManager
from src.integration.adapters.base import BaseAdapter # Ensure BaseAdapter is imported for the check
from .services.vault_writer import VaultWriterService
from .services.memory_timeline import MemoryTimelineService
from .services.ghostbucks_ledger import GhostbucksLedger
from .services.automation_queue import AutomationQueueWriter
from .services.automation_events import AutomationEventBus

DEV_UNLOCK = os.getenv("GHOSTLIGHT_DEV_UNLOCK", "1") == "1"

# --- Logging Configuration ---
# Basic configuration, can be expanded (e.g., read from file)
LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        },
    },
    "handlers": {
        "console": {
            "level": "INFO", # Adjust level as needed (DEBUG, INFO, WARNING, ERROR)
            "formatter": "standard",
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout", # Default is stderr
        },
    },
    "loggers": {
        "": { # root logger
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False
        },
        "__main__": { # if __name__ == "__main__"
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False
        },
        "src": { # logger for the src module
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False
        },
        "uvicorn.error": {
            "level": "INFO",
            "handlers": ["console"],
            "propagate": False,
        },
        "uvicorn.access": {
            "handlers": ["console"],
            "level": "WARNING", # Reduce access log noise
            "propagate": False,
        },
    }
}

logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)

# --- Application Setup & Lifespan Management ---

# Initialize core components (will be done inside lifespan context)
integration_manager: IntegrationManager
orchestration_engine: OrchestrationEngine
context_manager: ContextManager
vault_writer: Optional[VaultWriterService]
timeline_service: Optional[MemoryTimelineService]
ghostbucks_ledger: Optional[GhostbucksLedger]
automation_writer: Optional[AutomationQueueWriter]
automation_events: AutomationEventBus = AutomationEventBus()
AUTOMATION_DIR = Path(os.getenv("DAMATRIX_AUTOMATION_DIR", "automation"))
AUTOMATION_LANES = {
    "ops": {
        "label": "Ghost God",
        "queue": AUTOMATION_DIR / "ops_queue.jsonl",
        "log": Path("logs/ghostgod_runner.log"),
    },
    "build": {
        "label": "Ghost Gang",
        "queue": AUTOMATION_DIR / "ghostgang_queue.jsonl",
        "log": Path("logs/ghostgang_runner.log"),
    },
    "open": {
        "label": "Experiments",
        "queue": AUTOMATION_DIR / "experiments_queue.jsonl",
        "log": Path("logs/experiments_runner.log"),
    },
    "mantis": {
        "label": "Mantis Spine",
        "queue": AUTOMATION_DIR / "mantis_queue.jsonl",
        "log": Path("logs/mantis_runner.log"),
    },
    "voice": {
        "label": "Ghostlight Voice",
        "queue": AUTOMATION_DIR / "voice_queue.jsonl",
        "log": Path("logs/voice_runner.log"),
    },
}
MODE_RUN_HISTORY = deque(maxlen=200)
MODE_RUN_INDEX: Dict[str, Dict[str, Any]] = {}

SUPER_SPINE_LOG = Path(os.getenv("DAMATRIX_SUPER_SPINE_LOG", "logs/super_spine_events.jsonl"))
AUTOMATION_EVENT_LISTENERS = set()

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
AUTONOMY_ROOT = Path(os.getenv("GHOSTLIGHT_AUTONOMY_DIR", str(WORKSPACE_ROOT / "ghostlight_autonomy")))
PROOF_DIR = Path(os.getenv("GHOSTLIGHT_PROOF_DIR", str(WORKSPACE_ROOT / "damatrix-lab" / "generated")))
VOICE_STATUS_FILE = AUTONOMY_ROOT / "status_reports" / "latest_reply.json"
LANE_STATUS_PATHS = {
    "core": AUTONOMY_ROOT / "status" / "lane_core.json",
    "hustle": AUTONOMY_ROOT / "hustle" / "status" / "lane_hustle.json",
}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Code to run on startup
    global integration_manager, orchestration_engine, context_manager, vault_writer, timeline_service, ghostbucks_ledger, automation_writer
    logger.info("Starting up damatrixgpt platform...")
    integration_manager = IntegrationManager()
    context_manager = ContextManager()
    orchestration_engine = OrchestrationEngine(integration_manager, context_manager)
    vault_base = Path(os.getenv("DAMATRIX_VAULT_DIR", "vault"))
    retention_days = int(os.getenv("DAMATRIX_VAULT_RETENTION_DAYS", "14"))
    vault_writer = VaultWriterService(vault_base, retention_days)
    await vault_writer.start()
    timeline_service = MemoryTimelineService(vault_base)
    await timeline_service.start()
    ghostbucks_path = Path(os.getenv("DAMATRIX_GHOSTBUCKS_LEDGER", "damatrix-lab/ghostbucks_ledger.jsonl"))
    ghostbucks_ledger = GhostbucksLedger(ghostbucks_path)
    await ghostbucks_ledger.start()
    automation_dir = AUTOMATION_DIR
    automation_writer = AutomationQueueWriter(automation_dir)

    # --- Adapter Registration (Fixed) ---
    try:
        adapters_dir = os.path.join(os.path.dirname(__file__), "integration", "adapters")
        package_name = "src.integration.adapters" # Use the full package path
        # Ensure adapters_dir exists
        if not os.path.isdir(adapters_dir):
            raise FileNotFoundError(f"Adapters directory not found: {adapters_dir}")
            
        for filename in os.listdir(adapters_dir):
            if filename.endswith("_adapter.py") and not filename.startswith("base") and not filename.startswith("__"):
                module_name_short = filename[:-3] # e.g., dummy_adapter
                if module_name_short == 'elvis_adapter':
                    logger.info('Skipping legacy Elvis adapter (handled inside SuperSpines).')
                    continue
                full_module_name = f"{package_name}.{module_name_short}"
                try:
                    # Use importlib.import_module
                    module = importlib.import_module(full_module_name)
                    for name, obj in module.__dict__.items():
                        # Simplified check: Look for classes ending in 'Adapter' defined in the module
                        if isinstance(obj, type) and name.endswith("Adapter") and obj.__module__ == full_module_name:
                            # TODO: Restore issubclass(obj, BaseAdapter) check once import issues are fully resolved
                            logger.info(f"Found potential adapter class: {name} in {full_module_name}")
                            # Instantiate and register
                            adapter_instance = obj({}) # Pass empty config for now
                            # Use class name for registration ID (lowercase)
                            adapter_id = name.lower()
                            integration_manager.register_adapter(adapter_id, adapter_instance)
                except ImportError as e:
                    logger.error(f"Failed to import adapter module {full_module_name}: {e}")
                except Exception as e:
                     logger.error(f"Error processing/registering adapter from {full_module_name}: {e}")
    except FileNotFoundError as e:
        logger.warning(str(e))
    except Exception as e:
        logger.error(f"Error during dynamic adapter loading: {e}")

    if not integration_manager.get_all_adapters():
        logger.warning("No adapters were registered. The application might not function correctly.")
        
    logger.info("Startup complete.")
    yield # Application runs here
    # Code to run on shutdown
    logger.info("Shutting down damatrixgpt platform...")
    if orchestration_engine:
        await orchestration_engine.close() # Close the HTTP client
    if vault_writer:
        await vault_writer.stop()
    if timeline_service:
        await timeline_service.stop()
    if ghostbucks_ledger:
        await ghostbucks_ledger.stop()
    logger.info("Shutdown complete.")

app = FastAPI(title="damatrixgpt Platform", version="0.3.0", lifespan=lifespan)

# Allow Showcase UI + localhost tooling to hit the API directly
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://0.0.0.0:3001",
        "http://localhost:3003",
        "http://127.0.0.1:3003",
        "http://0.0.0.0:3003",
        "http://localhost:3008",
        "http://127.0.0.1:3008",
        "http://0.0.0.0:3008",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:4174",
        "http://127.0.0.1:4174",
        "http://0.0.0.0:4174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- API Endpoints ---

class ExecuteRequest(BaseModel):
    prompt: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None
    strategy: Optional[str] = None

class ExecuteResponse(BaseModel):
    session_id: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

class ModeRequest(BaseModel):
    mode: str
    brief: Optional[str] = None
    payload: Optional[Dict[str, Any]] = None
    iterations: Optional[int] = None
    session_id: Optional[str] = None

class ModeResponse(BaseModel):
    session_id: str
    mode: str
    result: Dict[str, Any]

class ModeKillRequest(BaseModel):
    session_id: str
    reason: Optional[str] = None

class ModeHistoryResponse(BaseModel):
    runs: List[Dict[str, Any]]


class VaultLogEntry(BaseModel):
    role: Optional[str] = "assistant"
    text: str
    adapter: Optional[str] = None
    timestamp: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None

class VaultLogRequest(BaseModel):
    lane: Optional[str] = "lane1"
    entries: List[VaultLogEntry]

class TimelineEntry(BaseModel):
    id: str
    timestamp: Optional[str]
    lane: Optional[str]
    role: Optional[str]
    text: Optional[str]
    adapter: Optional[str]
    meta: Optional[Dict[str, Any]] = None
    tags: List[str] = Field(default_factory=list)
    pinned: bool = False

class MemoryTimelineResponse(BaseModel):
    entries: List[TimelineEntry]
    has_more: bool


class SuperSpineEvent(BaseModel):
    timestamp: str
    module: str
    status: str
    release: Optional[str] = None
    super_spine: Optional[str] = None
    lane_tags: List[str] = Field(default_factory=list)
    error: Optional[str] = None


class SuperSpineEventsResponse(BaseModel):
    events: List[SuperSpineEvent]

class PinRequest(BaseModel):
    entry_id: str
    pinned: Optional[bool] = True

class DeleteRequest(BaseModel):
    entry_id: str

class GhostbucksLogRequest(BaseModel):
    lane: str
    adapter: str
    data: Dict[str, Any]

class TriggerEventPayload(BaseModel):
    type: str
    message: str
    lane: Optional[str] = None
    level: Optional[str] = None
    meta: Dict[str, Any] = Field(default_factory=dict)

class TriggerDispatchRequest(BaseModel):
    events: List[TriggerEventPayload]
    prompt: Optional[str] = None
    source: Optional[str] = "ghost_trigger"

class VoicePromptRequest(BaseModel):
    prompt: str
    source: Optional[str] = "console"
    user: Optional[str] = None
    meta: Dict[str, Any] = Field(default_factory=dict)

class VoicePromptResponse(BaseModel):
    prompt_id: str
    lane: str
    queue_path: str

class VoiceReply(BaseModel):
    prompt_id: str
    prompt: str
    response: Dict[str, Any]
    timestamp: str
    source: Optional[str] = None
    user: Optional[str] = None
    meta: Dict[str, Any] = Field(default_factory=dict)

class VoiceLatestResponse(BaseModel):
    status: str
    reply: Optional[VoiceReply] = None

class MemoryExportRequest(BaseModel):
    date: Optional[str] = None
    format: str = "json"

class UnlockRequest(BaseModel):
    passphrase: str

def _queue_snapshot(queue_path: Path, max_entries: int = 5) -> dict:
    data = {
        'queue_path': str(queue_path),
        'size_bytes': 0,
        'pending': 0,
        'recent': [],
    }
    if not queue_path.exists():
        return data
    try:
        data['size_bytes'] = queue_path.stat().st_size
        lines = [ln for ln in queue_path.read_text(encoding='utf-8').splitlines() if ln.strip()]
        data['pending'] = len(lines)
        recent: List[dict] = []
        for line in lines[-max_entries:]:
            try:
                recent.append(json.loads(line))
            except Exception:
                recent.append({'raw': line})
        data['recent'] = recent
    except Exception as exc:
        data['error'] = str(exc)
    return data



def _load_roadmap_state() -> dict:
    state_path = AUTONOMY_ROOT / 'roadmap_state.json'
    if not state_path.exists():
        return {}
    try:
        return json.loads(state_path.read_text(encoding='utf-8'))
    except Exception as exc:
        return {'error': str(exc)}

@app.get("/api/lanes/{lane_id}/status")
def get_lane_status(lane_id: str):
    lane_key = lane_id.lower()
    status_path = LANE_STATUS_PATHS.get(lane_key)
    if not status_path:
        raise HTTPException(status_code=404, detail="unknown lane")
    if not status_path.exists():
        raise HTTPException(status_code=404, detail="status not available")
    try:
        payload = json.loads(status_path.read_text(encoding='utf-8'))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"unable to read status: {exc}")
    payload.setdefault('lane', lane_key)
    return payload



def _proof_stats() -> dict:
    stats = {'count': 0}
    if not PROOF_DIR.exists():
        return stats
    files = list(PROOF_DIR.glob('ghost*task_*.json'))
    stats['count'] = len(files)
    if files:
        latest = max(files, key=lambda p: p.stat().st_mtime)
        stats['latest'] = latest.name
        stats['latest_mtime'] = datetime.utcfromtimestamp(latest.stat().st_mtime).isoformat() + 'Z'
    return stats

@app.post("/execute", response_model=ExecuteResponse)
async def execute_task(request_body: ExecuteRequest):
    """Main endpoint to interact with the damatrixgpt agent."""
    session_id = request_body.session_id or str(uuid.uuid4())
    logger.info(f"Received request for session: {session_id}")

    request_dict = request_body.dict(exclude_unset=True)

    try:
        # Pass the full request dictionary to the engine
        # Note: recursion_depth is handled internally by the engine now
        result = await orchestration_engine.execute(request_dict, session_id)
        
        if "error" in result:
             logger.error(f"Execution error for session {session_id}: {result['error']}")
             raise HTTPException(status_code=500, detail=result["error"])
        
        logger.info(f"Execution successful for session {session_id}")
        return ExecuteResponse(session_id=session_id, result=result)

    except HTTPException as http_exc:
        raise http_exc
    except Exception as e:
        logger.exception(f"Unhandled exception during execution for session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/modes/run", response_model=ModeResponse)
async def run_mode(mode_request: ModeRequest):
    session_id = mode_request.session_id or str(uuid.uuid4())
    logger.info(f"Mode request received: {mode_request.mode} (session {session_id})")
    mode_payload = mode_request.dict(exclude_unset=True)

    entry = {
        "session_id": session_id,
        "mode": mode_request.mode,
        "brief": mode_request.brief,
        "status": "running",
        "started_at": datetime.utcnow().isoformat(),
    }
    MODE_RUN_INDEX[session_id] = entry
    MODE_RUN_HISTORY.appendleft(entry)
    await automation_events.publish(
        lane="ops",
        action="mode_start",
        payload={"session_id": session_id, "mode": mode_request.mode, "brief": mode_request.brief},
    )

    try:
        mode_result = await orchestration_engine.run_mode(mode_request.mode, mode_payload, session_id)
        if "error" in mode_result:
            entry["status"] = "error"
            entry["error"] = mode_result["error"]
            entry["finished_at"] = datetime.utcnow().isoformat()
            await automation_events.publish(
                lane="ops",
                action="mode_error",
                payload={"session_id": session_id, "mode": mode_request.mode, "error": mode_result["error"]},
            )
            logger.error(f"Mode {mode_request.mode} failed: {mode_result['error']}")
            raise HTTPException(status_code=400, detail=mode_result["error"])
        entry["status"] = "success"
        entry["finished_at"] = datetime.utcnow().isoformat()
        entry["result"] = mode_result
        await automation_events.publish(
            lane="ops",
            action="mode_success",
            payload={"session_id": session_id, "mode": mode_request.mode},
        )
        return ModeResponse(session_id=session_id, mode=mode_request.mode, result=mode_result)
    except HTTPException as exc:
        entry = MODE_RUN_INDEX.get(session_id)
        if entry:
            entry.setdefault("finished_at", datetime.utcnow().isoformat())
            entry["status"] = entry.get("status", "error") if entry.get("status") != "running" else "error"
            entry["error"] = str(exc.detail)
            await automation_events.publish(
                lane="ops",
                action="mode_error",
                payload={"session_id": session_id, "mode": mode_request.mode, "error": str(exc.detail)},
            )
        raise
    except Exception as e:
        entry = MODE_RUN_INDEX.get(session_id)
        if entry:
            entry["status"] = "error"
            entry["error"] = str(e)
            entry["finished_at"] = datetime.utcnow().isoformat()
            await automation_events.publish(
                lane="ops",
                action="mode_error",
                payload={"session_id": session_id, "mode": mode_request.mode, "error": str(e)},
            )
        logger.exception(f"Unhandled exception during mode execution for session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/console/helpers/trigger_all")
def trigger_all_helpers():
    helpers = ["mode_kitchen_dance", "mode_super_cook", "mode_infinity", "mode_monad", "mode_philosopher", "mode_teleios_bloom", "mode_daviralghost_v12", "mode_teleios_bloom"]
    return {"status": "ok", "helpers": helpers}

@app.post("/modes/kill")
async def kill_mode(request: ModeKillRequest):
    entry = MODE_RUN_INDEX.get(request.session_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Session ID not found")

    if entry.get("status") in {"success", "error", "cancelled"}:
        return {"status": entry["status"], "message": "Mode already finished"}

    entry["status"] = "cancel_requested"
    entry["cancel_reason"] = request.reason
    entry["cancel_requested_at"] = datetime.utcnow().isoformat()

    await automation_events.publish(
        lane="ops",
        action="mode_cancel",
        payload={
            "session_id": request.session_id,
            "mode": entry.get("mode"),
            "reason": request.reason,
        },
    )

    return {"status": "cancel_requested"}


@app.get("/modes/history", response_model=ModeHistoryResponse)
def get_mode_history(limit: int = 50):
    runs = list(MODE_RUN_HISTORY)[:limit]
    return ModeHistoryResponse(runs=runs)

@app.post("/ghostlight/memory/log")
async def log_memory(request: VaultLogRequest):
    if not vault_writer:
        raise HTTPException(status_code=503, detail="Vault writer unavailable")
    if not request.entries:
        raise HTTPException(status_code=400, detail="No entries provided")
    await vault_writer.write_entries(request.lane or "lane1", [entry.dict() for entry in request.entries])
    return {"status": "ok"}

@app.get("/ghostlight/memory/status")
def memory_status():
    if not vault_writer:
        raise HTTPException(status_code=503, detail="Vault writer unavailable")
    stats = vault_writer.status()
    return {
        "retention_days": stats.retention_days,
        "current_file": str(stats.current_file),
        "entries_today": stats.entries_today,
        "current_file_size_bytes": stats.current_file_size,
        "vault_dir_gb": stats.vault_dir_size,
        "archive_dir_gb": stats.archive_dir_size,
        "last_rotation": stats.last_rotation,
    }

@app.get("/ghostlight/memory/timeline", response_model=MemoryTimelineResponse)
async def memory_timeline(
    date: Optional[str] = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    lane: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    tag: Optional[str] = Query(None),
):
    if not timeline_service:
        raise HTTPException(status_code=503, detail="Timeline service unavailable")
    data = await timeline_service.list_entries(date=date, offset=offset, limit=limit, lane=lane, role=role, tag=tag)
    entries = [TimelineEntry(**entry) for entry in data["entries"]]
    return MemoryTimelineResponse(entries=entries, has_more=data.get("has_more", False))


def _count_queue_entries(queue_path: Path) -> int:
    if not queue_path.exists():
        return 0
    try:
        with queue_path.open('r', encoding='utf-8') as handle:
            return sum(1 for line in handle if line.strip())
    except FileNotFoundError:
        return 0


def _read_last_json_line(log_path: Path) -> Optional[Dict[str, Any]]:
    if not log_path.exists():
        return None
    try:
        with log_path.open('r', encoding='utf-8') as handle:
            lines = handle.readlines()
    except FileNotFoundError:
        return None
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            continue
    return None


def _read_super_spine_events(limit: int) -> List[SuperSpineEvent]:
    if not SUPER_SPINE_LOG.exists():
        return []
    try:
        with SUPER_SPINE_LOG.open('r', encoding='utf-8') as handle:
            lines = handle.readlines()[-limit:]
    except FileNotFoundError:
        return []
    events: List[SuperSpineEvent] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        payload.setdefault('timestamp', payload.get('ts'))
        payload.setdefault('lane_tags', payload.get('lane_tags') or [])
        events.append(SuperSpineEvent(**payload))
    return events


@app.get('/ghostlight/super_spine/events', response_model=SuperSpineEventsResponse)
def super_spine_events(limit: int = Query(100, ge=1, le=500)):
    return SuperSpineEventsResponse(events=_read_super_spine_events(limit))


@app.get('/ghostlight/automation/events')
async def automation_events_stream():
    async def event_generator():
        listener_id, queue = await automation_events.subscribe()
        try:
            for event in automation_events.latest_events():
                yield f"data: {json.dumps(event.__dict__)}\n\n"
            while True:
                event = await queue.get()
                yield f"data: {json.dumps(event.__dict__)}\n\n"
        finally:
            await automation_events.unsubscribe(listener_id)

    return StreamingResponse(event_generator(), media_type='text/event-stream')


@app.post('/ghostlight/automation/events/test')
async def automation_event_test(lane: str = 'ops', action: str = 'test', payload: dict | None = None):
    await automation_events.publish(lane=lane, action=action, payload=payload or {})
    return {'status': 'ok'}


@app.post("/ghostlight/memory/pin")
async def pin_entry(request: PinRequest):
    if not timeline_service:
        raise HTTPException(status_code=503, detail="Timeline service unavailable")
    await timeline_service.set_pin(request.entry_id, bool(request.pinned))
    return {"status": "ok"}

@app.post("/ghostlight/memory/delete")
async def delete_entry(request: DeleteRequest, undo: Optional[bool] = False):
    if not timeline_service:
        raise HTTPException(status_code=503, detail="Timeline service unavailable")
    await timeline_service.soft_delete(request.entry_id, restore=bool(undo))
    return {"status": "ok"}

@app.post("/ghostlight/ghostbucks/log")
async def ghostbucks_log(request: GhostbucksLogRequest):
    if not ghostbucks_ledger:
        raise HTTPException(status_code=503, detail="Ghostbucks ledger unavailable")
    await ghostbucks_ledger.log(request.lane, request.adapter, request.data)
    return {"status": "ok"}

@app.post("/ghostlight/trigger/dispatch")
async def trigger_dispatch(request: TriggerDispatchRequest):
    if not automation_writer:
        raise HTTPException(status_code=503, detail="Automation writer unavailable")
    if not request.events:
        raise HTTPException(status_code=400, detail="No trigger events supplied")
    dispatched = []
    for event in request.events:
        try:
            result = await automation_writer.dispatch_event(
                event_type=event.type,
                message=event.message,
                lane=event.lane,
                meta=event.meta,
                source=request.source,
                prompt=request.prompt,
            )
            await automation_events.publish(
                lane=result.lane,
                action="queue",
                payload={"event_type": event.type, "message": event.message}
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        dispatched.append({
            "type": event.type,
            "lane": result.lane,
            "queue_path": str(result.queue_path),
        })
    return {"status": "ok", "dispatched": dispatched}

@app.post("/voice/prompt", response_model=VoicePromptResponse)
async def enqueue_voice_prompt(request: VoicePromptRequest):
    if not automation_writer:
        raise HTTPException(status_code=503, detail="Automation writer unavailable")
    prompt = (request.prompt or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt is required")
    prompt_id = str(uuid.uuid4())
    record = {
        "event_type": "voice_prompt",
        "message": prompt,
        "prompt_id": prompt_id,
        "prompt": prompt,
        "user": request.user,
        "source": request.source or "console",
        "meta": request.meta or {},
    }
    result = await automation_writer.enqueue("VOICE", record)
    await automation_events.publish(
        lane=result.lane.lower(),
        action="queue",
        payload={"prompt_id": prompt_id, "message": prompt}
    )
    return VoicePromptResponse(prompt_id=prompt_id, lane=result.lane, queue_path=str(result.queue_path))

@app.get("/voice/latest", response_model=VoiceLatestResponse)
async def get_latest_voice_reply():
    if not VOICE_STATUS_FILE.exists():
        return VoiceLatestResponse(status="empty", reply=None)
    try:
        data = json.loads(VOICE_STATUS_FILE.read_text(encoding="utf-8"))
        return VoiceLatestResponse(status="ok", reply=data)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to read voice status: {exc}")

@app.get("/ghostlight/automation/status")
def automation_status():
    lanes = {}
    for lane_id, cfg in AUTOMATION_LANES.items():
        queue_path = cfg["queue"]
        log_path = cfg["log"]
        lanes[lane_id] = {
            "label": cfg["label"],
            "queue_path": str(queue_path),
            "queue_length": _count_queue_entries(queue_path),
            "last_run": _read_last_json_line(log_path),
        }
    return {"timestamp": datetime.utcnow().isoformat(), "lanes": lanes}


@app.post("/ghostlight/memory/export")
async def memory_export(request: MemoryExportRequest):
    if not timeline_service:
        raise HTTPException(status_code=503, detail="Timeline service unavailable")
    data = await timeline_service.list_entries(date=request.date)
    if request.format == "md":
        content = "\n\n".join(
            f"## {entry['timestamp']} — {entry['lane']}\n{entry['text']}"
            for entry in data["entries"]
        )
        return {"content": content}
    return data

@app.post("/ghostlight/unlock")
async def unlock_console(request: UnlockRequest):
    if DEV_UNLOCK:
        return {"status": "ok", "mode": "dev"}
    adapter = integration_manager.get_adapter("ghostlightadapter") if integration_manager else None
    if not adapter:
        raise HTTPException(status_code=503, detail="ghostlightadapter unavailable")
    try:
        await adapter.execute(request_data={"action": "verify_passphrase", "passphrase": request.passphrase})
    except Exception as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    return {"status": "ok"}

@app.get("/health")
def health_check():
    """Basic health check endpoint."""
    # Ensure components are initialized before checking
    adapters = list(integration_manager.get_all_adapters().keys()) if integration_manager else []
    return {"status": "ok", "adapters_loaded": adapters}

# --- Run Instructions (for local testing) ---
# ... (Instructions remain the same) ...
# Example API Call for self-critique:
# curl -X POST "http://localhost:8000/execute" -H "Content-Type: application/json" -d 		\'{ "strategy": "self_critique", "payload": { "text_to_critique": "This is the initial idea to be reviewed." } }\'		



@app.get("/automation/status")
async def automation_status():
    timestamp = datetime.utcnow().isoformat() + "Z"
    lanes = {}
    for key, cfg in AUTOMATION_LANES.items():
        lane_data = _queue_snapshot(cfg['queue'])
        lane_data['label'] = cfg['label']
        lanes[key] = lane_data

    response = {
        "timestamp": timestamp,
        "lanes": lanes,
        "mode_runs": list(MODE_RUN_HISTORY),
        "roadmap": _load_roadmap_state(),
        "proofs": _proof_stats(),
    }
    return response
