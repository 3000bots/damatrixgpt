# src/context/manager.py

from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

class ContextManager:
    """Manages conversational context and user state for different sessions."""

    def __init__(self):
        # Simple in-memory storage for now. Replace with persistent storage (e.g., DB) for production.
        self.session_contexts: Dict[str, Dict[str, Any]] = {}

    def get_context(self, session_id: str) -> Dict[str, Any]:
        """Retrieves the context for a given session ID."""
        if session_id not in self.session_contexts:
            logger.info(f"Creating new context for session: {session_id}")
            # Initialize with a basic structure
            self.session_contexts[session_id] = {
                "history": [],
                "user_profile": {},
                "session_state": {}
            }
        return self.session_contexts[session_id]

    def update_context(self, session_id: str, updates: Dict[str, Any]):
        """Updates the context for a given session ID."""
        if session_id not in self.session_contexts:
            logger.warning(f"Attempted to update context for non-existent session: {session_id}. Creating new context.")
            self.get_context(session_id) # Ensure context exists
        
        # Simple merge for now. More sophisticated merging might be needed.
        # Especially for history (append) vs profile/state (overwrite/merge)
        current_context = self.session_contexts[session_id]
        
        # Example: Append to history if provided
        if "history_add" in updates:
            current_context["history"].append(updates["history_add"])
            # Limit history size if needed
            # current_context["history"] = current_context["history"][-MAX_HISTORY:]
            del updates["history_add"]

        # Update other parts
        for key, value in updates.items():
            if key in current_context and isinstance(current_context[key], dict) and isinstance(value, dict):
                current_context[key].update(value) # Merge dictionaries
            else:
                current_context[key] = value # Overwrite other types or create new keys
                
        logger.debug(f"Updated context for session {session_id}: {self.session_contexts[session_id]}")

    def clear_context(self, session_id: str):
        """Clears the context for a given session ID."""
        if session_id in self.session_contexts:
            del self.session_contexts[session_id]
            logger.info(f"Cleared context for session: {session_id}")
        else:
            logger.warning(f"Attempted to clear context for non-existent session: {session_id}")

# Placeholder for a more sophisticated User Profile module
# class UserProfileManager:
#     def get_profile(self, user_id: str) -> Dict[str, Any]:
#         # Load user profile from DB or other source
#         pass
#     def update_profile(self, user_id: str, updates: Dict[str, Any]):
#         # Update user profile in DB
#         pass

