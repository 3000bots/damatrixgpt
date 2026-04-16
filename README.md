# DamatrixGPT

DamatrixGPT is the orchestrator API behind the Damatrix / Ghostlight automation stack.
It runs a FastAPI brain that loads every registered adapter, routes strategies into lane-specific automation queues, and keeps a persistent vault of context, memory, and ghostbucks transactions.

## Overview
- **FastAPI core** (see `src/main.py`) with a lifespan hook that boots:
- IntegrationManager → dynamically loads adapters from `src/integration/adapters`
- OrchestrationEngine → executes strategies against adapters
- ContextManager → tracks session state
- Vault/Memories/Ghostbucks services → write JSONL logs into `vault/` + `damatrix-lab/`
- Automation queue writers for Ghost God (ops), Ghost Gang (build), Experiments, Mantis, and Voice lanes
- **Automation queues** live under `automation/*.jsonl`. SuperSpine runners pick up work from those files.
- **Showcase UI** (in the `damatrixgpt-showcase` repo) talks to this API on `http://localhost:8000`.
- **Proof artifacts** (images, transcripts, etc.) get dropped into `damatrix-lab/generated`.

## Repo layout
```
damatrixgpt
├── DEV_NOTES.md # live checklist / troubleshooting notes
├── requirements.txt # FastAPI + orchestration deps
├── src/
│ ├── main.py # FastAPI app + adapter loader + endpoints
│ ├── context/ # session + state helpers
│ ├── integration/
│ │ ├── adapters/ # every *_adapter.py plug-in
│ │ └── manager.py
│ ├── orchestration/ # execution engine
│ └── services/ # vault writer, timeline, ghostbucks, automation queues
├── automation/ # lane queues (ops/build/open/mantis/voice)
├── vault/ # archived conversations + meta info
├── damatrix-lab/ # ghostbucks ledger + generated proof artifacts
└── logs/ # uvicorn + runner logs
```

## Quickstart
```bash
# 1) Create a virtualenv
cd damatrixgpt
python3 -m venv .venv
source .venv/bin/activate

# 2) Install deps
pip install --upgrade pip
pip install -r requirements.txt

# 3) Launch the API
uvicorn src.main:app --reload --port 8000
```

- Health check: `curl http://localhost:8000/health`
- Example execute call:
```bash
curl -X POST http://localhost:8000/execute \
-H "Content-Type: application/json" \
-d '{"strategy":"self_critique","payload":{"text_to_critique":"Example"}}'
```

## Environment variables

| Var | Purpose | Default |
| --- | --- | --- |
| `GHOSTLIGHT_DEV_UNLOCK` | Enables admin-only endpoints | `1` |
| `DAMATRIX_AUTOMATION_DIR` | Location of queue files | `automation/` |
| `DAMATRIX_SUPER_SPINE_LOG` | JSONL log for super-spine events | `logs/super_spine_events.jsonl` |
| `DAMATRIX_VAULT_DIR` | Root for vault exports | `vault/` |
| `DAMATRIX_VAULT_RETENTION_DAYS` | Auto-prune cutoff | `14` |
| `DAMATRIX_GHOSTBUCKS_LEDGER` | Ledger path | `damatrix-lab/ghostbucks_ledger.jsonl` |
| Adapter-specific vars | e.g. `ELVIS_BASE_URL`, `ELVIS_API_KEY`, `VIDEO_AGENT_API_KEY`, etc. | see adapters |

Create a `.env` (or export via shell) if you need to override defaults.

## Adapter lifecycle
1. Drop a new file in `src/integration/adapters/` named `foo_adapter.py`.
2. Define a class ending in `Adapter` (e.g., `FooAdapter`).
3. On startup, the loader imports every `*_adapter.py`, instantiates the class once, and registers it using the lowercase class name (`fooadapter`).
4. Strategies call adapters via `IntegrationManager`.

If an adapter needs config, read from `os.getenv()` for now. TODO: upgrade the loader to pass JSON config.

## Automation lanes

| Lane key | Label | Queue file | Log |
| --- | --- | --- | --- |
| `ops` | Ghost God | `automation/ops_queue.jsonl` | `logs/ghostgod_runner.log` |
| `build` | Ghost Gang | `automation/ghostgang_queue.jsonl` | `logs/ghostgang_runner.log` |
| `open` | Experiments | `automation/experiments_queue.jsonl` | `logs/experiments_runner.log` |
| `mantis` | Mantis Spine | `automation/mantis_queue.jsonl` | `logs/mantis_runner.log` |
| `voice` | Ghostlight Voice | `automation/voice_queue.jsonl` | `logs/voice_runner.log` |

SuperSpine runners pull from those queues and write progress back into `ghostlight_autonomy/status/*`.

## Common tasks
- Add a new adapter → drop file, restart server, verify `/health` lists it.
- Tail vault logs → `tail -f vault/2026-04-08.jsonl`.
- Export timeline → `GET /timeline?date=YYYY-MM-DD`.
- Dispatch automation event → `POST /automation/events`.
- Pull voice replies → `GET /voice/latest`.

## Roadmap / TODO
- Expand `requirements.txt` (httpx, pydantic-settings, etc.) so a clean venv works.
- Add `.gitignore` + remove checked-in virtualenvs (`venv_old_*`).
- Ship basic integration tests via pytest `TestClient`.
- Document the handshake with `damatrixgpt-showcase` (ports, expected payload).
- Convert logs in `logs/` to rotating files to avoid growth spikes.
- Harden adapter loader (restore `issubclass` check once circular imports are resolved).
