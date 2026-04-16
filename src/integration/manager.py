# src/integration/manager.py

import importlib
import os
import pkgutil
from typing import Any, Dict, Optional, Type

from .adapters.base import BaseAdapter

class IntegrationManager:
    """Manages the loading and access of AI tool adapters."""

    def __init__(self):
        self.adapters: Dict[str, BaseAdapter] = {}
        # Removed dynamic loading from __init__ to allow registration from main
        # self._adapter_classes: Dict[str, Type[BaseAdapter]] = {}
        # self._load_adapter_classes()

    # def _load_adapter_classes(self):
    #     """Dynamically discover and load adapter classes from the adapters directory."""
    #     # ... (Dynamic loading logic moved to main.py for simplicity during startup) ...

    def register_adapter(self, adapter_id: str, adapter_instance: BaseAdapter):
        """Registers an initialized adapter instance."""
        adapter_id = adapter_id.lower()
        if adapter_id in self.adapters:
            print(f"Warning: Adapter {adapter_id} already registered. Overwriting.")
        self.adapters[adapter_id] = adapter_instance
        print(f"Successfully registered adapter: {adapter_id}")

    def get_adapter(self, adapter_id: str) -> Optional[BaseAdapter]:
        """Get an initialized adapter instance by its ID."""
        return self.adapters.get(adapter_id.lower())

    def get_all_adapters(self) -> Dict[str, BaseAdapter]:
        """Get a dictionary of all registered adapter instances."""
        return self.adapters

    def get_initialized_adapter_ids(self) -> list[str]:
        """List the IDs of all successfully registered adapter instances."""
        return list(self.adapters.keys())

# Removed previous dynamic loading and initialization logic from here
# It is now handled in main.py during application lifespan startup

