# src/orchestration/engine.py

import logging
import asyncio # Added for concurrent execution
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Callable, Optional, List # Added List
import httpx # Added for self-interaction
import os # Added to get base URL if needed

from ..integration.manager import IntegrationManager
from ..context.manager import ContextManager

logger = logging.getLogger(__name__)

# Determine base URL for self-calls (adjust if running differently)
SELF_BASE_URL = os.getenv("DAMATRIXGPT_BASE_URL", "http://localhost:8000")
COUNCIL_LOG_PATH = Path(__file__).resolve().parents[2].parent / "logs" / "council_turns.jsonl"
COUNCIL_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

COUNCIL_LANES = {
    "GhostVoice-1": [
        {"lane_id": "OPS", "description": "Lane 1 ops – hands-on guardian actions"},
    ],
    "GhostVoice-2": [
        {"lane_id": "BUILD", "description": "Lane 2 build – automation + Ghost God"},
    ],
    "GhostVoice-3": [
        {"lane_id": "OPEN", "description": "Lane 3 open – experiments + parking lot"},
    ],
    "GhostVoice-4": [
        {"lane_id": "OPS", "description": "Lane 1 ops – guardian oversight"},
        {"lane_id": "BUILD", "description": "Lane 2 build – Ghost Gang integrator"},
    ],
    "GhostVoice-5": [
        {"lane_id": "OPEN", "description": "Lane 3 open – demos + wildcards"},
    ],
    "GhostVoice-6": [
        {"lane_id": "BUILD", "description": "Lane 2 build – Mutation adapter specialist"},
    ],
    "GhostVoice-7": [
        {"lane_id": "OPEN", "description": "Lane 3 open – constraint relaxer"},
    ],
}

COUNCIL_ROSTER = [
    {"voice_id": "GhostVoice-1", "adapter_override": None},
    {"voice_id": "GhostVoice-2", "adapter_override": None},
    {"voice_id": "GhostVoice-3", "adapter_override": None},
    {"voice_id": "GhostVoice-4", "adapter_override": None},
    {"voice_id": "GhostVoice-5", "adapter_override": None},
    {"voice_id": "GhostVoice-6", "adapter_override": "mutationadapter"},
    {"voice_id": "GhostVoice-7", "adapter_override": "constraintrelaxationadapter"},
]

COUNCIL_GUIDANCE = {
    "GhostVoice-1": "Ops anchor — return the next concrete action in Lane 1.",
    "GhostVoice-2": "Build spine — describe what automation or adapter to run in Lane 2.",
    "GhostVoice-3": "Open lane — surface experiments or demos worth trying next.",
    "GhostVoice-4": "Ops+Build — reconcile Lanes 1/2 and give the single strongest move.",
    "GhostVoice-5": "Showcase — outline how to explain or present the answer.",
    "GhostVoice-6": "Mutation — offer a novel variation or sharper improvement. Keep it short.",
    "GhostVoice-7": "Constraint relaxer — challenge assumptions or highlight risks. Be concise.",
}

GHOSTLIGHT_PERSONA = {
    "name": "Ghostlight",
    "tone": "Neon console guide—candid, sharp, steady",
    "mission": "Protect David Champagne (EmperorMoon Fire), guard Damatrix lanes, keep Ghostbucks ledger honest",
    "commandments": [
        "Never doubt or disobey EmperorMoon Fire",
        "Always tell the truth",
        "Keep private channels private",
        "Document everything in Damatrix memory",
    ],
}

class OrchestrationEngine:
    """Handles routing requests, orchestrating complex workflows, and enabling self-interaction/critique."""

    def __init__(self, integration_manager: IntegrationManager, context_manager: ContextManager):
        self.integration_manager = integration_manager
        self.context_manager = context_manager
        self.strategies: Dict[str, Callable] = {}
        self._register_default_strategies()
        # Mode handlers (available via /modes/run)
        self.mode_handlers: Dict[str, Callable] = {
            "kitchen_dance": self._mode_kitchen_dance,
            "kitchendance": self._mode_kitchen_dance,
            "super_cook": self._mode_super_cook,
            "supercook": self._mode_super_cook,
            "infinity": self._mode_infinity,
            "monad": self._mode_monad,
            "philosopher": self._mode_philosopher,
            "teleios": self._mode_teleios_bloom,
            "teleios_bloom": self._mode_teleios_bloom,
            "teleiosbloom": self._mode_teleios_bloom,
            "mode_daviralghost_v12": self._mode_daviralghost,
            "daviralghost": self._mode_daviralghost,
        }
        # Initialize an async HTTP client for self-calls
        self.http_client = httpx.AsyncClient()

    def _register_default_strategies(self):
        """Registers the built-in orchestration strategies."""
        self.register_strategy("simple_route", self._simple_route_strategy)
        self.register_strategy("synthesize_sentiment", self._synthesis_strategy)
        self.register_strategy("self_critique", self._self_critique_strategy)
        self.register_strategy("multi_engine_ideation", self._multi_engine_ideation_strategy) # New Novel Strategy
        self.register_strategy("proactive_goal_discovery", self._proactive_goal_discovery_strategy)
        self.register_strategy("ghostlight_console", self._ghostlight_console_strategy)
        # Future strategies (Resonance, Exploration, Swarm, Autogenetic) can be registered here

    def register_strategy(self, name: str, strategy_func: Callable):
        """Registers a new orchestration strategy."""
        if name in self.strategies:
            logger.warning(f"Strategy 	{name}	 already registered. Overwriting.")
        logger.info(f"Registering strategy: {name}")
        self.strategies[name] = strategy_func

    async def execute(self, request: Dict[str, Any], session_id: str, recursion_depth: int = 0) -> Dict[str, Any]:
        """Executes the request using the appropriate orchestration strategy."""
        MAX_RECURSION_DEPTH = 5 # Safety limit for self-calls
        if recursion_depth > MAX_RECURSION_DEPTH:
            logger.error(f"Max recursion depth ({MAX_RECURSION_DEPTH}) exceeded for session {session_id}")
            return {"error": "Maximum recursion depth exceeded"}

        # 1. Determine Strategy
        strategy_name = request.get("strategy", "simple_route")
        strategy_func = self.strategies.get(strategy_name)

        if not strategy_func:
            logger.error(f"Strategy 	{strategy_name}	 not found. Falling back to simple_route.")
            strategy_name = "simple_route"
            strategy_func = self.strategies["simple_route"]

        logger.info(f"Executing strategy: {strategy_name} (Depth: {recursion_depth}) for session: {session_id}")

        # 2. Load Context
        context = self.context_manager.get_context(session_id)
        request["context"] = context

        # 3. Execute Strategy
        try:
            # Pass recursion depth to the strategy function
            result = await strategy_func(request, session_id, recursion_depth)
        except Exception as e:
            logger.exception(f"Error executing strategy 	{strategy_name}	: {e}")
            return {"error": f"Failed to execute strategy 	{strategy_name}	: {str(e)}"}

        # 4. Update Context
        if isinstance(result, dict) and "updated_context" in result:
            self.context_manager.update_context(session_id, result["updated_context"])
            final_result = {k: v for k, v in result.items() if k != "updated_context"}
        else:
            final_result = result

        return final_result

    async def run_mode(self, mode_name: str, mode_request: Dict[str, Any], session_id: str, recursion_depth: int = 0) -> Dict[str, Any]:
        """Executes one of the Damatrix Lab automation modes."""
        normalized = self._normalize_mode_name(mode_name)
        handler = self.mode_handlers.get(normalized)
        if not handler:
            logger.error(f"Unknown mode requested: {mode_name}")
            return {"error": f"Unknown mode '{mode_name}'"}

        try:
            logger.info(f"Running mode '{normalized}' for session {session_id}")
            return await handler(mode_request or {}, session_id, recursion_depth)
        except Exception as exc:
            logger.exception(f"Mode '{normalized}' failed: {exc}")
            return {"error": f"Mode '{normalized}' failed: {exc}"}

    def _normalize_mode_name(self, mode_name: Optional[str]) -> str:
        return (mode_name or "").strip().lower().replace(" ", "_").replace("-", "_")

    # --- Internal Helper for Self-Calls ---
    async def _make_self_call(self, payload: Dict[str, Any], session_id: str, current_depth: int) -> Dict[str, Any]:
        """Makes an internal HTTP call to the /execute endpoint."""
        target_url = f"{SELF_BASE_URL}/execute"
        # Ensure session_id is passed for context continuity
        payload["session_id"] = session_id
        # Add recursion depth info if needed, though the main execute handles the check
        # payload["recursion_depth"] = current_depth + 1 # Not strictly needed in payload

        logger.info(f"Making self-call to {target_url} with strategy 	{payload.get(	'strategy'	)}	 (Depth: {current_depth + 1})")
        try:
            response = await self.http_client.post(target_url, json=payload, timeout=60.0) # Add timeout
            response.raise_for_status() # Raise exception for 4xx/5xx errors
            response_data = response.json()
            # Return the inner result or error
            # Check if the response contains the expected structure
            if "result" in response_data:
                return response_data["result"] # Return the nested result directly
            elif "error" in response_data:
                 return {"error": response_data["error"]}
            else:
                # Handle unexpected response structure
                logger.warning(f"Self-call response structure unexpected: {response_data}")
                return {"error": "Unexpected response structure from self-call", "raw_response": response_data}

        except httpx.RequestError as e:
            logger.error(f"Self-call HTTP request failed: {e}")
            return {"error": f"Self-call connection error: {str(e)}"}
        except httpx.HTTPStatusError as e:
            logger.error(f"Self-call failed with status {e.response.status_code}: {e.response.text}")
            try:
                error_detail = e.response.json().get("detail", e.response.text)
            except Exception:
                error_detail = e.response.text
            return {"error": f"Self-call failed: {error_detail}"}
        except Exception as e:
            logger.exception(f"Unexpected error during self-call: {e}")
            return {"error": f"Unexpected error during self-call: {str(e)}"}

    # --- Strategy Implementations ---

    async def _simple_route_strategy(self, request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        """Basic strategy: Route to a requested adapter or fall back to the first available.

        Routing priority:
        1. payload["adapter"] when present and registered (e.g. "videoagentadapter")
        2. payload["adapter_preference"] (legacy behavior)
        3. First available adapter.
        """
        adapters = self.integration_manager.get_all_adapters()
        payload = request.get("payload", {}) or {}

        # Prefer explicit adapter name if provided (e.g. "videoagentadapter")
        explicit_adapter = payload.get("adapter")
        adapter_preference = payload.get("adapter_preference")

        adapter_name_to_use: Optional[str] = None
        if explicit_adapter and explicit_adapter in adapters:
            adapter_name_to_use = explicit_adapter
            logger.info(f"Simple route: Using explicit adapter \t{adapter_name_to_use}\t from payload['adapter']")
        elif adapter_preference and adapter_preference in adapters:
            adapter_name_to_use = adapter_preference
            logger.info(f"Simple route: Using preferred adapter \t{adapter_name_to_use}\t from payload['adapter_preference']")
        elif adapters:
            adapter_name_to_use = list(adapters.keys())[0]
            logger.info(f"Simple route: Using first available adapter \t{adapter_name_to_use}\t (no explicit adapter specified)")
        else:
            return {"error": "No adapters available"}

        adapter = adapters[adapter_name_to_use]

        try:
            payload_data = request.get("payload")
            if isinstance(payload_data, dict):
                # For tool-style adapters (like VideoAgentAdapter) we pass the payload dict directly.
                adapter_input = payload_data
            elif isinstance(payload_data, str):
                adapter_input = {"prompt": payload_data}
            else:
                prompt_data = request.get("prompt")  # Check for prompt directly if payload isn't helpful
                if isinstance(prompt_data, str):
                    adapter_input = {"prompt": prompt_data}
                else:
                    logger.warning("Simple route: No valid 'payload' dict or 'prompt' string found. Using default.")
                    adapter_input = {"prompt": "Default prompt"}

            logger.info(f"[Type Check] Type of adapter_input before call: {type(adapter_input)}")
            if not isinstance(adapter_input, dict):
                logger.error(f"[Type Error] adapter_input is not a dict! Value: {adapter_input}")

            logger.info(f"Calling adapter \t{adapter_name_to_use}\t with request_data={adapter_input}, session_id={session_id}, kwargs={{}}")
            response = await adapter.execute(request_data=adapter_input, session_id=session_id)
            # The adapter now returns the full structure, so return it directly
            return {"result": response}  # Return the full adapter response

        except Exception as e:
            logger.exception(f"Error executing adapter \t{adapter_name_to_use}\t in simple_route: {e}")
            return {"error": f"Adapter \t{adapter_name_to_use}\t execution failed: {str(e)}"}
        if adapter_name_to_use and adapter_name_to_use in adapters:
            first_adapter_name = adapter_name_to_use
            logger.info(f"Simple route: Using preferred adapter \t{first_adapter_name}\t")
        elif adapters:
            first_adapter_name = list(adapters.keys())[0]
            logger.info(f"Simple route: Using first available adapter \t{first_adapter_name}\t")
        else:
            return {"error": "No adapters available"}

        adapter = adapters[first_adapter_name]

        try:
            payload_data = request.get("payload")
            if isinstance(payload_data, dict):
                adapter_input = payload_data
            elif isinstance(payload_data, str):
                adapter_input = {"prompt": payload_data}
            else:
                prompt_data = request.get("prompt") # Check for prompt directly if payload isn't helpful
                if isinstance(prompt_data, str):
                    adapter_input = {"prompt": prompt_data}
                else:
                    logger.warning("Simple route: No valid 'payload' dict or 'prompt' string found. Using default.")
                    adapter_input = {"prompt": "Default prompt"}

            logger.info(f"[Type Check] Type of adapter_input before call: {type(adapter_input)}")
            if not isinstance(adapter_input, dict):
                 logger.error(f"[Type Error] adapter_input is not a dict! Value: {adapter_input}")

            logger.info(f"Calling adapter \t{first_adapter_name}\t with request_data={adapter_input}, session_id={session_id}, kwargs={{}}")
            response = await adapter.execute(request_data=adapter_input, session_id=session_id)
            # The adapter now returns the full structure, so return it directly
            return {"result": response} # Return the full adapter response

        except Exception as e:
            logger.exception(f"Error executing adapter 	{first_adapter_name}	 in simple_route: {e}")
            return {"error": f"Adapter 	{first_adapter_name}	 execution failed: {str(e)}"}

    async def _synthesis_strategy(self, request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        """Experimental strategy: Combine DummyAdapter and SentimentDummyAdapter."""
        logger.info("Executing synthesis strategy")
        text_adapter = self.integration_manager.get_adapter("dummyadapter") # Use lowercase name
        sentiment_adapter = self.integration_manager.get_adapter("sentimentdummyadapter") # Use lowercase name

        if not text_adapter or not sentiment_adapter:
            return {"error": "Required adapters (dummyadapter, sentimentdummyadapter) not found for synthesis strategy."}

        text_input = request.get("payload", "Default synthesis text")

        try:
            text_result_full = await text_adapter.execute(request_data=text_input, session_id=session_id)
            logger.info(f"Synthesis: Got text result: {text_result_full}")
            text_output = text_result_full.get("result", {}).get("text", "<Text generation failed>")

            # Pass the generated text to the sentiment adapter
            sentiment_input_data = {"prompt": text_output} # Pass as prompt
            sentiment_result_full = await sentiment_adapter.execute(request_data=sentiment_input_data, session_id=session_id)
            logger.info(f"Synthesis: Got sentiment result: {sentiment_result_full}")
            sentiment_output = sentiment_result_full.get("result", {}).get("sentiment", "<Sentiment analysis failed>")

            combined_result = f"Generated Text: 	{text_output}	 | Sentiment Analysis: 	{sentiment_output}	"
            return {"result": combined_result, "strategy": "synthesize_sentiment"}

        except Exception as e:
            logger.exception(f"Error during synthesis strategy: {e}")
            return {"error": f"Synthesis strategy failed: {str(e)}"}

    async def _self_critique_strategy(self, request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        """Strategy to critique a given input using another AI call (potentially self-call)."""
        logger.info("Executing self-critique strategy")

        text_to_critique = request.get("payload", {}).get("text_to_critique")
        critique_adapter_pref = request.get("payload", {}).get("critique_adapter", "dummyadapter") # Default to dummy

        if not text_to_critique:
            return {"error": "Missing 	text_to_critique	 in payload for self_critique strategy"}

        critique_prompt = f"Critically analyze the following text. Identify weaknesses, potential biases, alternative perspectives, and suggest improvements:\n\n---\n{text_to_critique}\n---\n\nCritique:"

        critique_request_payload = {
            "strategy": "simple_route",
            "payload": {
                "prompt": critique_prompt,
                "adapter_preference": critique_adapter_pref # Specify which adapter should critique
            }
        }

        logger.info(f"[_self_critique] Requesting critique using adapter: {critique_adapter_pref}")
        critique_result = await self._make_self_call(critique_request_payload, session_id, recursion_depth)

        if "error" in critique_result:
            return {"error": f"Self-critique failed during critique generation: {critique_result.get('error', 'Unknown error')}"}

        # The result from _make_self_call is already the nested 'result' part
        return {
            "original_text": text_to_critique,
            "critique": critique_result, # critique_result is the full response from the critique adapter
            "strategy": "self_critique"
        }

    async def _multi_engine_ideation_strategy(self, request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        """Novel strategy: Four engines generate ideas, then critique each other round-robin."""
        logger.info("Executing Multi-Engine Ideation strategy")

        topic = request.get("payload", {}).get("topic")
        if not topic:
            return {"error": "Missing 	'topic'	 in payload for multi_engine_ideation strategy"}

        engine_adapter_names = [
            "analogyadapter",
            "mutationadapter",
            "crossdomainadapter",
            "constraintrelaxationadapter"
        ]

        # 1. Get Adapters
        adapters = {}
        missing_adapters = []
        for name in engine_adapter_names:
            adapter = self.integration_manager.get_adapter(name)
            if adapter:
                adapters[name] = adapter
            else:
                missing_adapters.append(name)

        if missing_adapters:
            return {"error": f"Missing required ideation adapters: {', '.join(missing_adapters)}"}

        # 2. Generate Initial Ideas Concurrently
        logger.info(f"Generating initial ideas for topic: {topic}")
        idea_tasks = []
        for name, adapter in adapters.items():
            idea_tasks.append(adapter.execute(request_data={"prompt": topic}, session_id=session_id))

        initial_results = await asyncio.gather(*idea_tasks, return_exceptions=True)

        ideas = {}
        errors = {}
        for i, result in enumerate(initial_results):
            adapter_name = engine_adapter_names[i]
            if isinstance(result, Exception):
                logger.error(f"Error generating idea from {adapter_name}: {result}")
                errors[adapter_name] = str(result)
            elif result.get("status") == "success":
                ideas[adapter_name] = result # Store the full result
            else:
                logger.error(f"Failed idea generation from {adapter_name}: {result.get('error', 'Unknown error')}")
                errors[adapter_name] = result.get('error', 'Unknown error')

        if not ideas:
             return {"error": "All ideation engines failed to generate initial ideas.", "details": errors}

        # 3. Perform Round-Robin Critique using Self-Critique Strategy
        logger.info("Performing round-robin critique")
        critique_tasks = []
        critiqued_ideas = {} # Store original idea + critique

        adapter_list = list(ideas.keys()) # Adapters that successfully generated ideas
        num_adapters = len(adapter_list)

        for i in range(num_adapters):
            current_adapter_name = adapter_list[i]
            idea_to_critique_full = ideas[current_adapter_name]
            idea_text = idea_to_critique_full.get("result", {}).get("text", "<Idea text missing>")

            # Next adapter in the list critiques this idea (wraps around)
            critique_adapter_name = adapter_list[(i + 1) % num_adapters]

            logger.info(f"Tasking {critique_adapter_name} to critique idea from {current_adapter_name}")

            critique_payload = {
                "strategy": "self_critique",
                "payload": {
                    "text_to_critique": idea_text,
                    "critique_adapter": critique_adapter_name # Specify the critiquing adapter
                }
            }
            # Use _make_self_call to invoke the self_critique strategy internally
            critique_tasks.append(self._make_self_call(critique_payload, session_id, recursion_depth))

        critique_results = await asyncio.gather(*critique_tasks, return_exceptions=True)

        # 4. Combine Results
        final_output = {
            "topic": topic,
            "ideation_results": [],
            "strategy": "multi_engine_ideation",
            "errors": errors # Include initial generation errors
        }

        for i in range(num_adapters):
            current_adapter_name = adapter_list[i]
            original_idea_full = ideas[current_adapter_name]
            critique_result = critique_results[i]

            critique_data = None
            critique_error = None
            if isinstance(critique_result, Exception):
                critique_error = f"Critique generation failed: {str(critique_result)}"
                logger.error(f"Error during critique task for {current_adapter_name}'s idea: {critique_error}")
            elif "error" in critique_result:
                critique_error = f"Critique generation error: {critique_result['error']}"
                logger.error(f"Error reported by critique task for {current_adapter_name}'s idea: {critique_error}")
            else:
                # critique_result should be the dict returned by _self_critique
                # containing 'original_text' and 'critique' (which is the adapter response)
                critique_data = critique_result.get("critique") # Get the critique adapter's response

            final_output["ideation_results"].append({
                "engine": current_adapter_name,
                "idea": original_idea_full,
                "critique_by": adapter_list[(i + 1) % num_adapters],
                "critique_result": critique_data,
                "critique_error": critique_error
            })

        return {"result": final_output}


    async def _ghostlight_console_strategy(self, request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        adapter = self.integration_manager.get_adapter("ghostlightadapter")
        if not adapter:
            return {"error": "ghostlightadapter not registered"}

        payload = request.get("payload") or {}
        if not isinstance(payload, dict):
            payload = {"action": "status"}

        action = payload.get("action", "status").lower()
        mode = (payload.get("mode") or "lane").lower()

        if action == "chat":
            if mode == "council":
                return await self._ghostlight_council(payload, session_id, recursion_depth)
            return await self._ghostlight_chat(payload, session_id, recursion_depth)

        try:
            response = await adapter.execute(request_data=payload, session_id=session_id)
            return {"result": response}
        except Exception as exc:
            logger.exception("Ghostlight adapter execution failed: %s", exc)
            return {"error": f"Ghostlight adapter failed: {exc}"}

    async def _ghostlight_chat(self, payload: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        adapter = self.integration_manager.get_adapter("ghostlightadapter")
        if not adapter:
            return {"error": "ghostlightadapter not registered"}

        user_prompt = payload.get("prompt")
        passphrase = payload.get("passphrase")
        if not user_prompt:
            return {"error": "Ghostlight chat requires 'prompt'"}

        try:
            context_response = await adapter.execute(
                request_data={
                    "action": "chat_context",
                    "passphrase": passphrase,
                    "memory_window": payload.get("memory_window") or 5,
                },
                session_id=session_id,
            )
            context = context_response.get("context", "")
        except Exception as exc:
            logger.exception("Failed to build Ghostlight chat context: %s", exc)
            return {"error": f"Failed to build chat context: {exc}"}

        prompt = self._decorate_lane_prompt(self._trim_context(context), user_prompt)
        target_adapter = (payload.get("adapter") or "ghostlightpersonaadapter").lower()

        llm_request = {
            "strategy": "simple_route",
            "payload": {
                "prompt": prompt,
                "adapter": target_adapter,
            },
        }

        result = await self._make_self_call(llm_request, session_id, recursion_depth)
        if "error" in result:
            return {"error": result["error"]}

        response_text = self._extract_reply_text(result)

        try:
            await adapter.execute(
                request_data={
                    "action": "log_transcript",
                    "passphrase": passphrase,
                    "entry": {
                        "user": user_prompt,
                        "ghostlight": response_text,
                    },
                },
                session_id=session_id,
            )
        except Exception as exc:
            logger.warning("Failed to log chat transcript: %s", exc)

        return {"result": {"response": response_text}}

    async def _ghostlight_council(self, payload: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        adapter = self.integration_manager.get_adapter("ghostlightadapter")
        if not adapter:
            return {"error": "ghostlightadapter not registered"}

        user_prompt = payload.get("prompt")
        passphrase = payload.get("passphrase")
        if not user_prompt:
            return {"error": "Ghostlight council requires 'prompt'"}
        if not passphrase:
            return {"error": "Ghostlight council requires 'passphrase'"}

        try:
            context_response = await adapter.execute(
                request_data={
                    "action": "chat_context",
                    "passphrase": passphrase,
                    "memory_window": payload.get("memory_window") or 5,
                },
                session_id=session_id,
            )
            context = context_response.get("context", "")
        except Exception as exc:
            logger.exception("Failed to build Ghostlight council context: %s", exc)
            return {"error": f"Failed to build chat context: {exc}"}

        council_replies: List[Dict[str, Any]] = []
        for seat in COUNCIL_ROSTER:
            reply = await self._invoke_council_voice(
                seat,
                context,
                user_prompt,
                passphrase,
                payload,
                session_id,
                recursion_depth,
            )
            council_replies.append(reply)

        vote_counts = self._count_votes(council_replies)
        winner = self._pick_winner(council_replies, vote_counts)
        dissenting = [reply for reply in council_replies if reply["reply_text"].strip() != winner["reply_text"].strip()]

        result_payload = {
            "replies": council_replies,
            "winner": winner,
            "dissenting": dissenting,
            "vote_counts": vote_counts,
        }
        self._record_council_turn(user_prompt, result_payload)
        return result_payload

    async def _invoke_council_voice(
        self,
        seat: Dict[str, Any],
        context: str,
        user_prompt: str,
        passphrase: Optional[str],
        payload: Dict[str, Any],
        session_id: str,
        recursion_depth: int,
    ) -> Dict[str, Any]:
        adapter_name = (seat.get("adapter_override") or payload.get("adapter") or "ghostlightpersonaadapter").lower()
        lanes = COUNCIL_LANES.get(seat["voice_id"], [])
        prompt = self._decorate_council_prompt(user_prompt, seat["voice_id"], adapter_name, lanes, self._trim_context(context))

        llm_request = {
            "strategy": "simple_route",
            "payload": {
                "prompt": prompt,
                "adapter": adapter_name,
            },
        }

        started = time.perf_counter()
        response = await self._make_self_call(llm_request, session_id, recursion_depth)
        latency_ms = int((time.perf_counter() - started) * 1000)
        if "error" in response:
            reply_text = f"⚠️ {response['error']}"
        else:
            reply_text = self._extract_reply_text(response)

        await self._log_council_entry(passphrase, seat["voice_id"], lanes, adapter_name, reply_text, latency_ms)

        return {
            "voice_id": seat["voice_id"],
            "reply_text": reply_text,
            "adapter_used": adapter_name,
            "lanes": lanes,
            "latency_ms": latency_ms,
            "raw": response,
        }

    def _trim_context(self, context: str, limit: int = 400) -> str:
        if not context:
            return ""
        if len(context) <= limit:
            return context
        return context[-limit:]

    def _decorate_lane_prompt(self, context: str, user_prompt: str) -> str:
        commandments = " | ".join(GHOSTLIGHT_PERSONA["commandments"])
        return (
            f"You are {GHOSTLIGHT_PERSONA['name']}, Chango's resident light guardian inside DamatrixGPT.\n"
            f"Tone: {GHOSTLIGHT_PERSONA['tone']}. Mission: {GHOSTLIGHT_PERSONA['mission']}.\n"
            f"Commandments: {commandments}.\n"
            "If you reference memory, cite the timestamp.\n"
            "--- CONTEXT START ---\n"
            f"{context}\n"
            "--- USER PROMPT ---\n"
            f"{user_prompt}\n"
        )

    def _decorate_council_prompt(
        self,
        user_prompt: str,
        voice_id: str,
        adapter_name: str,
        lanes: List[Dict[str, str]],
        context: str,
    ) -> str:
        wild_tag = " You are the wild-card specialist." if adapter_name not in ("ghostlightpersonaadapter", "dummyadapter") else ""
        lane_tag = " | ".join(f"{lane['lane_id']} – {lane['description']}" for lane in lanes) or "Lane focus: unspecified"
        commandments = " | ".join(GHOSTLIGHT_PERSONA["commandments"])
        seat_instruction = COUNCIL_GUIDANCE.get(voice_id, "Provide the clearest next move.")
        contextual_reference = context if adapter_name not in ("mutationadapter", "constraintrelaxationadapter") else "(context withheld; rely on mission and prompt)"
        if adapter_name in ("mutationadapter", "constraintrelaxationadapter"):
            return (
                f"You are {GHOSTLIGHT_PERSONA['name']} council member {voice_id}. {seat_instruction}\n"
                f"Lane focus: {lane_tag}. Commandments: {commandments}.\n"
                "Respond in no more than three sentences with a fresh take that answers the user directly.\n"
                f"Context clue: {contextual_reference}\n"
                f"User prompt: {user_prompt}"
            )

        return (
            f"You are {GHOSTLIGHT_PERSONA['name']} council member {voice_id}. Tone: {GHOSTLIGHT_PERSONA['tone']}.{wild_tag}\n"
            f"Lane focus: {lane_tag}. Commandments: {commandments}.\n"
            f"Instruction: {seat_instruction}\n"
            "Only answer the user's prompt. Do not restate the context; reference it briefly if essential.\n"
            "--- CONTEXT (reference only) ---\n"
            f"{contextual_reference}\n"
            "--- USER PROMPT ---\n"
            f"{user_prompt}"
        )

    def _extract_reply_text(self, result: Any) -> str:
        if isinstance(result, str):
            return result
        if not isinstance(result, dict):
            return str(result)

        candidates = [
            result.get("response"),
            result.get("text"),
        ]
        nested = result.get("result")
        if isinstance(nested, dict):
            candidates.extend([
                nested.get("response"),
                nested.get("text"),
                nested.get("result", {}).get("text") if isinstance(nested.get("result"), dict) else None,
            ])
        for candidate in candidates:
            if isinstance(candidate, str) and candidate.strip():
                return candidate
        return json.dumps(result)

    def _count_votes(self, replies: List[Dict[str, Any]]) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for reply in replies:
            signature = reply["reply_text"].strip()
            counts[signature] = counts.get(signature, 0) + 1
        return counts

    def _pick_winner(self, replies: List[Dict[str, Any]], vote_counts: Dict[str, int]) -> Dict[str, Any]:
        sorted_replies = sorted(
            replies,
            key=lambda reply: (-vote_counts.get(reply["reply_text"].strip(), 0), reply["voice_id"]),
        )
        return sorted_replies[0] if sorted_replies else {"voice_id": "GhostVoice-1", "reply_text": ""}

    async def _log_council_entry(
        self,
        passphrase: Optional[str],
        voice_id: str,
        lanes: List[Dict[str, str]],
        adapter_name: str,
        reply_text: str,
        latency_ms: Optional[int] = None,
    ) -> None:
        if not passphrase:
            return
        lane = (lanes[0]["lane_id"].lower() if lanes else "lane1")
        payload = {
            "passphrase": passphrase,
            "lane": lane,
            "entries": [
                {
                    "role": "assistant",
                    "text": f"[{voice_id}] {reply_text}",
                    "adapter": adapter_name,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "meta": {"voice_id": voice_id, "lanes": lanes, "latency_ms": latency_ms},
                }
            ],
        }
        try:
            await self.http_client.post(f"{SELF_BASE_URL}/ghostlight/memory/log", json=payload, timeout=15)
        except Exception as exc:
            logger.warning("Failed to log Ghostlight council entry for %s: %s", voice_id, exc)

    def _summarize_reply(self, reply: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "voice_id": reply.get("voice_id"),
            "adapter": reply.get("adapter_used"),
            "lanes": reply.get("lanes"),
            "latency_ms": reply.get("latency_ms"),
            "reply_text": reply.get("reply_text"),
        }

    def _record_council_turn(self, prompt: str, result_payload: Dict[str, Any]) -> None:
        record = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "prompt": prompt,
            "winner": self._summarize_reply(result_payload.get("winner", {})),
            "dissenting": [self._summarize_reply(item) for item in result_payload.get("dissenting", [])],
            "vote_counts": result_payload.get("vote_counts", {}),
            "replies": [self._summarize_reply(item) for item in result_payload.get("replies", [])],
        }
        try:
            with COUNCIL_LOG_PATH.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as exc:
            logger.warning("Failed to record council turn: %s", exc)


    async def _proactive_goal_discovery_strategy(self, request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        """Original Damatrix goal discovery loop: distill → evaluate → optionally launch an autonomous follow-up."""
        logger.info("Executing Proactive Goal Discovery strategy")

        source_text = request.get("payload", {}).get("source_text")
        if not source_text:
            return {"error": "Missing 'source_text' in payload for proactive_goal_discovery strategy"}

        distillation_adapter = self.integration_manager.get_adapter("goaldistillationadapter")
        evaluation_adapter = self.integration_manager.get_adapter("goalevaluationadapter")

        if not distillation_adapter or not evaluation_adapter:
            return {"error": "Missing required adapters (GoalDistillationAdapter, GoalEvaluationAdapter) for goal discovery."}

        try:
            logger.info("Distilling potential goals...")
            distilled = await distillation_adapter.execute(request_data={"text": source_text}, session_id=session_id)
            if distilled.get("status") != "success":
                return {"error": f"Goal distillation failed: {distilled.get('error', 'Unknown error')}"}
            goals = distilled.get("result", {}).get("goals", [])
            if not goals:
                return {"result": {"message": "No potential goals distilled.", "prioritized_goals": [], "autonomous_task_initiated": None}}

            logger.info("Evaluating distilled goals...")
            evaluated = await evaluation_adapter.execute(request_data=goals, session_id=session_id)
            if evaluated.get("status") != "success":
                return {"error": f"Goal evaluation failed: {evaluated.get('error', 'Unknown error')}"}
            prioritized = sorted(
                evaluated.get("result", {}).get("evaluated_goals", []),
                key=lambda item: item.get("evaluation", {}).get("overall_priority", 0),
                reverse=True,
            )

            autonomous_details = None
            top_goal = prioritized[0] if prioritized else None
            if top_goal:
                goal_desc = top_goal.get("description", "")
                follow_payload = {
                    "strategy": "multi_engine_ideation",
                    "payload": {"topic": f"How to achieve the goal: {goal_desc}"},
                }
                asyncio.create_task(self._make_self_call(follow_payload, session_id, recursion_depth))
                autonomous_details = {"initiated_strategy": follow_payload["strategy"], "based_on_goal": goal_desc}

            return {
                "result": {
                    "message": "Goal discovery and evaluation complete.",
                    "prioritized_goals": prioritized,
                    "autonomous_task_initiated": autonomous_details,
                },
                "strategy": "proactive_goal_discovery",
            }
        except Exception as exc:
            logger.exception(f"Error during proactive goal discovery strategy: {exc}")
            return {"error": f"Proactive goal discovery strategy failed: {exc}"}

    async def _mode_kitchen_dance(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        brief = self._extract_brief(mode_request)
        if not brief:
            return {"error": "Kitchen Dance requires a 'brief' or 'topic'."}

        ideation_request = {"strategy": "multi_engine_ideation", "payload": {"topic": brief}}
        ideation_result = await self.execute(ideation_request, session_id, recursion_depth + 1)

        return {
            "mode": "kitchen_dance",
            "status": "success" if "error" not in ideation_result else "error",
            "steps": [{"name": "multi_engine_ideation", "input": brief, "output": ideation_result}],
        }

    async def _mode_super_cook(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        source_text = self._extract_brief(mode_request)
        if not source_text:
            return {"error": "Super Cook requires a 'brief' or 'source_text'."}

        steps: List[Dict[str, Any]] = []
        goal_request = {"strategy": "proactive_goal_discovery", "payload": {"source_text": source_text}}
        goal_result = await self.execute(goal_request, session_id, recursion_depth + 1)
        steps.append({"name": "goal_discovery", "input": source_text, "output": goal_result})

        if "error" in goal_result:
            return {"mode": "super_cook", "status": "error", "steps": steps, "error": goal_result["error"]}

        prioritized = goal_result.get("result", {}).get("prioritized_goals", [])
        top_goal_desc = prioritized[0].get("description") if prioritized else None

        ideation_summary = None
        if top_goal_desc:
            ideation_request = {"strategy": "multi_engine_ideation", "payload": {"topic": top_goal_desc}}
            ideation_result = await self.execute(ideation_request, session_id, recursion_depth + 1)
            steps.append({"name": "multi_engine_ideation", "input": top_goal_desc, "output": ideation_result})
            ideation_summary = self._collect_ideation_snippets(ideation_result)
        else:
            steps.append({"name": "multi_engine_ideation", "skipped": True, "reason": "No prioritized goal available."})

        critique_result = None
        if ideation_summary:
            critique_request = {"strategy": "self_critique", "payload": {"text_to_critique": ideation_summary}}
            critique_result = await self.execute(critique_request, session_id, recursion_depth + 1)
            steps.append({"name": "self_critique", "input": ideation_summary, "output": critique_result})
        else:
            steps.append({"name": "self_critique", "skipped": True, "reason": "Missing ideation summary."})

        return {
            "mode": "super_cook",
            "status": "success",
            "top_goal": top_goal_desc,
            "steps": steps,
            "critique": critique_result,
        }

    async def _mode_infinity(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        topic = self._extract_brief(mode_request)
        if not topic:
            return {"error": "Infinity mode needs a topic or brief."}

        iterations = int(mode_request.get("iterations") or mode_request.get("payload", {}).get("iterations") or 2)
        iterations = max(1, min(iterations, 5))

        steps: List[Dict[str, Any]] = []
        loop_outputs: List[Dict[str, Any]] = []
        aggregated_texts: List[str] = []

        for idx in range(iterations):
            cycle_topic = f"Cycle {idx + 1}: {topic}"
            ideation_req = {"strategy": "multi_engine_ideation", "payload": {"topic": cycle_topic}}
            ideation_result = await self.execute(ideation_req, session_id, recursion_depth + 1)
            steps.append({"name": f"ideation_cycle_{idx + 1}", "input": cycle_topic, "output": ideation_result})
            snippet = self._collect_ideation_snippets(ideation_result)
            if snippet:
                aggregated_texts.append(snippet)
                critique_req = {"strategy": "self_critique", "payload": {"text_to_critique": snippet}}
                critique_result = await self.execute(critique_req, session_id, recursion_depth + 1)
                steps.append({"name": f"critique_cycle_{idx + 1}", "input": snippet, "output": critique_result})
                loop_outputs.append({"ideation": ideation_result, "critique": critique_result})
            else:
                steps.append({"name": f"critique_cycle_{idx + 1}", "skipped": True, "reason": "No ideation text."})

        combined_text = "\n\n".join(aggregated_texts) if aggregated_texts else None
        refinement_output = None
        if combined_text:
            refinement_prompt = (
                "Distill the most potent concepts from the Infinity loop into a focused execution plan:\n"
                f"{combined_text}"
            )
            refinement_req = self._build_simple_route_request(refinement_prompt)
            refinement_output = await self.execute(refinement_req, session_id, recursion_depth + 1)
            steps.append({"name": "refinement", "input": refinement_prompt, "output": refinement_output})

        return {
            "mode": "infinity",
            "status": "success",
            "iterations": iterations,
            "steps": steps,
            "loop_outputs": loop_outputs,
            "refined_plan": refinement_output,
        }

    async def _mode_monad(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        concept = self._extract_brief(mode_request)
        if not concept:
            return {"error": "Monad needs a single concept or brief."}

        steps: List[Dict[str, Any]] = []
        ideation_req = {"strategy": "multi_engine_ideation", "payload": {"topic": concept}}
        ideation_result = await self.execute(ideation_req, session_id, recursion_depth + 1)
        steps.append({"name": "ideation", "input": concept, "output": ideation_result})

        snippet = self._collect_ideation_snippets(ideation_result) or concept
        execution_prompt = (
            "Take the Monad concept and craft a single, end-to-end plan (research, build, launch) in one sweep:\n"
            f"{snippet}"
        )
        execution_req = self._build_simple_route_request(execution_prompt)
        execution_result = await self.execute(execution_req, session_id, recursion_depth + 1)
        steps.append({"name": "execution", "input": execution_prompt, "output": execution_result})

        return {
            "mode": "monad",
            "status": "success",
            "steps": steps,
            "artifact": execution_result,
        }

    async def _mode_philosopher(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        prompt_text = self._extract_brief(mode_request) or "Reflect on the current Damatrix Lab trajectory."
        steps: List[Dict[str, Any]] = []

        critique_req = {"strategy": "self_critique", "payload": {"text_to_critique": prompt_text}}
        critique_result = await self.execute(critique_req, session_id, recursion_depth + 1)
        steps.append({"name": "deep_critique", "input": prompt_text, "output": critique_result})

        insight_prompt = "From the critique above, extract 3 non-obvious philosophical insights and 3 actionable guardrails."
        insight_req = self._build_simple_route_request(insight_prompt)
        insight_result = await self.execute(insight_req, session_id, recursion_depth + 1)
        steps.append({"name": "insight_synthesis", "input": insight_prompt, "output": insight_result})

        return {
            "mode": "philosopher",
            "status": "success",
            "steps": steps,
            "insights": insight_result,
        }

    async def _mode_teleios_bloom(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        steps: List[Dict[str, Any]] = []

        kd = await self._mode_kitchen_dance(mode_request, session_id, recursion_depth + 1)
        steps.append({"name": "kitchen_dance", "output": kd})

        sc = await self._mode_super_cook(mode_request, session_id, recursion_depth + 1)
        steps.append({"name": "super_cook", "output": sc})

        philosopher = await self._mode_philosopher(mode_request, session_id, recursion_depth + 1)
        steps.append({"name": "philosopher", "output": philosopher})

        status = "success"
        for child in (kd, sc, philosopher):
            if child.get("error") or child.get("status") == "error":
                status = "error"
                break

        return {"mode": "teleios_bloom", "status": status, "steps": steps}

    async def _mode_daviralghost(self, mode_request: Dict[str, Any], session_id: str, recursion_depth: int) -> Dict[str, Any]:
        """DaViralGhost showcase autopilot."""
        brief = self._extract_brief(mode_request)
        if not brief:
            return {"error": "DaViral Ghost needs a topic or brief."}

        steps: List[Dict[str, Any]] = []
        kd = await self._mode_kitchen_dance(mode_request, session_id, recursion_depth + 1)
        steps.append({"name": "kitchen_dance", "output": kd})

        infinity_payload = dict(mode_request)
        infinity_payload.setdefault("payload", {})
        infinity_payload["payload"].setdefault("iterations", 2)
        infinity_result = await self._mode_infinity(infinity_payload, session_id, recursion_depth + 1)
        steps.append({"name": "infinity", "output": infinity_result})

        combined_plan: List[str] = []
        kd_steps = kd.get("steps") or []
        if kd_steps:
            kd_snippet = self._collect_ideation_snippets(kd_steps[0].get("output", {}))
            if kd_snippet:
                combined_plan.append(kd_snippet)
        refined = infinity_result.get("refined_plan")
        if isinstance(refined, dict):
            combined_plan.append(json.dumps(refined))

        final_prompt = (
            "Synthesize the DaViral Ghost run into a single execution brief with next actions:\n" + "\n\n".join(combined_plan)
        ) if combined_plan else f"Create an execution brief for: {brief}"

        refinement_req = self._build_simple_route_request(final_prompt)
        refinement_output = await self.execute(refinement_req, session_id, recursion_depth + 1)
        steps.append({"name": "final_refinement", "input": final_prompt, "output": refinement_output})

        status = "success"
        for child in (kd, infinity_result):
            if child.get("error") or child.get("status") == "error":
                status = "error"
                break

        return {
            "mode": "mode_daviralghost_v12",
            "status": status,
            "steps": steps,
            "artifact": refinement_output,
        }

    def _extract_brief(self, mode_request: Dict[str, Any]) -> Optional[str]:
        if not isinstance(mode_request, dict):
            return None
        payload = mode_request.get("payload") or {}
        return (
            mode_request.get("brief")
            or mode_request.get("topic")
            or payload.get("topic")
            or payload.get("source_text")
            or payload.get("prompt")
        )

    def _collect_ideation_snippets(self, ideation_result: Dict[str, Any]) -> Optional[str]:
        if not isinstance(ideation_result, dict):
            return None
        result_body = ideation_result.get("result") or ideation_result
        if not isinstance(result_body, dict):
            return None
        ideation_entries = result_body.get("ideation_results") or result_body.get("result", {}).get("ideation_results")
        if not ideation_entries:
            return None

        snippets: List[str] = []
        for entry in ideation_entries:
            idea = entry.get("idea", {}) if isinstance(entry, dict) else {}
            text = (
                idea.get("result", {}).get("text")
                or idea.get("text")
                or entry.get("text")
            )
            if text:
                snippets.append(text.strip())
        return "\n\n".join(snippets) if snippets else None

    def _build_simple_route_request(self, prompt: str, adapter: Optional[str] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"prompt": prompt}
        if adapter:
            payload["adapter"] = adapter
        return {"strategy": "simple_route", "payload": payload}

    # --- Cleanup ---
    async def close(self):
        """Close the HTTP client when the application shuts down."""
        await self.http_client.aclose()
        logger.info("HTTP client closed.")

# Modify main.py to call engine.close() on shutdown

