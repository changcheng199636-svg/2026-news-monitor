"""Configuration management for news monitor."""

import os
from pathlib import Path
from typing import Any, Dict, List
import yaml


class Config:
    """Loads and provides access to configuration from YAML file."""

    def __init__(self, config_path: str | None = None):
        """
        Initialize config from YAML file.

        Args:
            config_path: Path to config.yaml. If None, looks for config/config.yaml relative to repo root.
        """
        if config_path is None:
            # Infer repo root from this file's location
            repo_root = Path(__file__).parent.parent.parent
            config_path = str(repo_root / "config" / "config.yaml")

        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Configuration file not found: {config_path}")

        with open(config_path, "r") as f:
            self._data = yaml.safe_load(f) or {}

    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value by dot-notation key (e.g., 'rss.queries')."""
        keys = key.split(".")
        value = self._data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return default
            else:
                return default
        return value

    def __getitem__(self, key: str) -> Any:
        """Direct dictionary-style access."""
        return self._data[key]

    @property
    def raw(self) -> Dict[str, Any]:
        """Access raw config dictionary."""
        return self._data


def load_config(config_path: str | None = None) -> Config:
    """Load configuration from file."""
    return Config(config_path)
