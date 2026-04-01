"""
jarvis.config — YAML configuration loader with sane defaults.
"""

import os
import yaml

DEFAULTS = {
    "wake_word": {
        "model": "hey_jarvis_v0.1",
        "threshold": 0.5,
        "cooldown": 5,
    },
    "actions": [],
    "audio": {
        "retry_attempts": 20,
        "retry_backoff": 0.5,
    },
    "notifications": {
        "enabled": True,
        "title": "JARVIS",
        "body": "Daddy's Home Protocol activated.",
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override into base, returning a new dict."""
    merged = base.copy()
    for key, value in override.items():
        if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _expand_paths(config: dict) -> dict:
    """Expand ~ and env vars in any string value that looks like a path."""
    if isinstance(config, dict):
        return {k: _expand_paths(v) for k, v in config.items()}
    if isinstance(config, list):
        return [_expand_paths(v) for v in config]
    if isinstance(config, str) and ("~" in config or "$" in config):
        return os.path.expandvars(os.path.expanduser(config))
    return config


def load_config(path: str = None) -> dict:
    """
    Load configuration from a YAML file, merged with defaults.

    Args:
        path: Path to the YAML config file. If None, looks for config.yaml
              in the project root (next to this package).

    Returns:
        A fully-merged configuration dictionary.
    """
    if path is None:
        # Default: config.yaml in the project root (parent of jarvis/)
        path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml")

    path = os.path.expanduser(path)

    if not os.path.isfile(path):
        print(f"[JARVIS] Config file not found at {path}, using defaults.")
        return _expand_paths(DEFAULTS.copy())

    with open(path, "r") as f:
        user_config = yaml.safe_load(f) or {}

    merged = _deep_merge(DEFAULTS, user_config)
    return _expand_paths(merged)
