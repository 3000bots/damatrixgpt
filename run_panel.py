#!/usr/bin/env python3
import json
import sys
import urllib.request
from pathlib import Path

DAMATRIX_URL = "http://localhost:8000/execute"
AGENTS_FILE = Path("video_agents.json")


def load_agents():
    if not AGENTS_FILE.exists():
        print(f"[WARN] {AGENTS_FILE} not found. Using empty agent list.")
        return []
    try:
        data = json.loads(AGENTS_FILE.read_text())
        if not isinstance(data, list):
            print(f"[WARN] {AGENTS_FILE} did not contain a list. Using empty agent list.")
            return []
        return data
    except Exception as e:
        print(f"[WARN] Failed to load {AGENTS_FILE}: {e}. Using empty agent list.")
        return []


def call_damatrix(payload: dict) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        DAMATRIX_URL, data=data, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        body = resp.read().decode("utf-8")
        return json.loads(body)


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 run_panel.py \"Your topic here\"")
        sys.exit(1)

    topic = sys.argv[1]
    print(f"=== Running panel pipeline for topic: {topic!r} ===\n")

    agents = load_agents()
    if not agents:
        print("[ERROR] No agents loaded from video_agents.json. Aborting.")
        sys.exit(1)

    print(f"[info] Loaded {len(agents)} agents from {AGENTS_FILE}\n")

    # 1) Register agents via videoagentadapter
    print("[1/3] Registering agents via videoagentadapter...")
    register_payload = {
        "strategy": "simple_route",
        "payload": {
            "adapter": "videoagentadapter",
            "action": "register_agents",
            "params": {"agents": agents},
        },
    }
    reg_result = call_damatrix(register_payload)
    print(json.dumps(reg_result.get("result", {}), indent=2))
    print()

    # 2) Create panel for this topic
    print("[2/3] Creating panel for this topic...")
    create_panel_payload = {
        "strategy": "simple_route",
        "payload": {
            "adapter": "videoagentadapter",
            "action": "create_panel",
            "params": {
                "topic": topic,
                "agents": [a["id"] for a in agents],
                "theme": "professional",
            },
        },
    }
    panel_result = call_damatrix(create_panel_payload)
    panel_info = panel_result.get("result", {}).get("result", {})
    print(json.dumps(panel_info, indent=2))
    print()

    # 3) Run multi_engine_ideation on this topic
    print("[3/3] Running multi_engine_ideation for topic...")
    ideation_payload = {
        "strategy": "multi_engine_ideation",
        "payload": {"topic": topic},
    }
    ideation_result = call_damatrix(ideation_payload)
    ideation_core = ideation_result.get("result", {}) or ideation_result.get("result", {})
    print(json.dumps(ideation_core, indent=2))

    print("\n=== Done. Panel + ideation printed above. ===")


if __name__ == "__main__":
    main()
