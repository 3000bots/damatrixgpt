# DamatrixGPT Dev Notes

## Quickstart
1. **Python env**
   ```bash
   cd damatrixgpt
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. **Run backend**
   ```bash
   uvicorn src.main:app --reload --port 8000
   ```
   - Startup logs should list every adapter registered under `src/integration/adapters/`.
   - If you see `No adapters were registered`, the UI will 500 because strategies have nothing to call.
3. **Health check**
   ```bash
   curl http://localhost:8000/health
   # → {"status":"ok","adapters_loaded":["alienbotadapter", ...]}
   ```
4. **Trigger an execution**
   ```bash
   curl -X POST http://localhost:8000/execute \
     -H "Content-Type: application/json" \
     -d '{"strategy":"self_critique","payload":{"text_to_critique":"Example"}}'
   ```

## Adapter Expectations
- Located in `src/integration/adapters/*_adapter.py`.
- Each adapter class name must end with `Adapter` so the dynamic loader in `src/main.py` picks it up.
- For now adapters are instantiated with an empty `{}` config. If a module needs API keys, add environment-variable reads internally or extend the loader to pass config.
- Known env hooks so far:
  - Elvis adapter → `ELVIS_BASE_URL`, `ELVIS_API_KEY` (or `ELVIS_SESSION_COOKIE`).
  - Video agent adapter → reads `VIDEO_AGENT_API_KEY` + persona file `video_agents.json`.
  - Alienbot adapter → `ALIENBOT_API_URL`, `ALIENBOT_API_KEY`.

## Known Issues
- **Frontend error “Cannot read properties of undefined (reading 'message')”**: Happens when `/execute` returns an error object instead of `{ result: { message: ... } }`. Fix by enforcing consistent response schema (or by returning richer error payloads and handling them in the showcase UI).
- **BaseAdapter import**: the loader intentionally skips the `issubclass` check because of circular import issues. Once we clean up the module pathing (`from src.integration.adapters.base import BaseAdapter`), re-enable the safety check.
- **Virtualenv checked in**: `damatrixgpt/venv/` exists in the repo. Consider removing it and adding to `.gitignore` to avoid conflicts.

## Next Steps
1. **Dependency sanity**: `requirements.txt` only lists FastAPI/Uvicorn/LangChain/LlamaIndex. Confirm additional libs (httpx, pydantic, openai, etc.) and add them so a clean install works.
2. **Adapter config**: Create a `config/example.env` with placeholders for any external systems (Elvis API base URL, video agent API keys, etc.).
3. **Integration test**: Write a simple pytest that spins up the FastAPI app via `TestClient` and asserts `/execute` succeeds with the dummy adapter. This prevents regressions when wiring more spines.
4. **Frontend wiring**: Document how `damatrixgpt-showcase` talks to this backend (expected host/port, payload). Once backend is stable, update the showcase README with the same info.

Keep this file updated as we bring Damatrix back online so anyone can spin it up without spelunking the code. 
