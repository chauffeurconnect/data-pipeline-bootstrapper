"""YAML config loader and validator for Data Pipeline Bootstrapper.

Loads a YAML config file, validates it against the JSON Schema,
and returns a fully parsed configuration dict with derived fields.

No network calls. No database connections. No external actions.
"""

import json
import os
from pathlib import Path
from typing import Any

import jsonschema
import yaml

# ── Schema path ────────────────────────────────────────────────────────
_SCHEMA_PATH = Path(__file__).parent / "config_schema.json"

with open(_SCHEMA_PATH) as f:
    _SCHEMA = json.load(f)


def load_config(config_path: str | Path) -> dict[str, Any]:
    """Load and validate a pipeline bootstrap config file.

    Args:
        config_path: Path to the YAML config file.

    Returns:
        Parsed and validated configuration dictionary.

    Raises:
        FileNotFoundError: If config_path does not exist.
        ValueError: If the YAML is invalid or fails schema validation.
        jsonschema.ValidationError: If the config violates the schema.
    """
    config_path = Path(config_path).expanduser().resolve()

    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    if config_path.suffix.lower() not in (".yaml", ".yml"):
        raise ValueError(
            f"Expected .yaml or .yml file, got '{config_path.suffix}'"
            f" — {config_path}"
        )

    # Load YAML
    with open(config_path) as f:
        try:
            config = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML in {config_path.name}: {e}") from e

    if config is None:
        raise ValueError(f"Empty config file: {config_path}")

    if not isinstance(config, dict):
        raise ValueError(
            f"Config must be a YAML mapping (dict), got "
            f"{type(config).__name__} in {config_path.name}"
        )

    # Validate against schema
    try:
        jsonschema.validate(instance=config, schema=_SCHEMA)
    except jsonschema.ValidationError as e:
        path = " → ".join(str(p) for p in e.absolute_path) if e.absolute_path else "<root>"
        raise ValueError(
            f"Config validation error at {path}: {e.message}"
        ) from e

    # Fill defaults
    config.setdefault("description", "")
    config.setdefault("python_version", "3.9+")

    return config


def get_source_types(config: dict[str, Any]) -> list[str]:
    """Return the unique source types present in the config."""
    return list(dict.fromkeys(s["type"] for s in config.get("sources", [])))


def get_sink_types(config: dict[str, Any]) -> list[str]:
    """Return the unique sink types present in the config."""
    return list(dict.fromkeys(s["type"] for s in config.get("sinks", [])))


def get_derived_flags(config: dict[str, Any]) -> dict[str, bool]:
    """Return boolean flags for conditional template rendering."""
    src_types = set(get_source_types(config))
    snk_types = set(get_sink_types(config))
    return {
        "has_csv_source": "csv" in src_types,
        "has_json_api_source": "json_api" in src_types,
        "has_postgresql_source": "postgresql" in src_types,
        "has_csv_sink": "csv" in snk_types,
        "has_json_sink": "json" in snk_types,
        "has_postgresql_sink": "postgresql" in snk_types,
    }
