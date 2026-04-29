"""Tests for config_loader — YAML loading, schema validation, derived fields."""

import json
import tempfile
from pathlib import Path

import pytest
import yaml

from pipeline_bootstrapper.config_loader import (
    get_derived_flags,
    get_sink_types,
    get_source_types,
    load_config,
)


# ── Helpers ────────────────────────────────────────────────────────────

def _write_config(data: dict, suffix: str = ".yaml") -> Path:
    """Write a dict to a temp YAML file and return its Path."""
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False, mode="w")
    yaml.dump(data, tmp)
    tmp.close()
    return Path(tmp.name)


def _config_path(data: dict) -> str:
    """Return the string path to a temp config file."""
    return str(_write_config(data))


# ── Valid configs ──────────────────────────────────────────────────────

VALID_MINIMAL = {
    "name": "my_pipeline",
    "sources": [{"type": "csv", "path": "data.csv"}],
    "transforms": [],
    "sinks": [{"type": "csv", "path": "output.csv"}],
}


def test_valid_minimal_config():
    """Minimal valid config loads without error."""
    cfg = load_config(_config_path(VALID_MINIMAL))
    assert cfg["name"] == "my_pipeline"
    assert cfg["python_version"] == "3.9+"
    assert cfg["description"] == ""


def test_valid_full_config():
    """Realistic multi-source, multi-sink config loads."""
    cfg = load_config(
        _config_path({
            "name": "full_pipeline",
            "description": "A full pipeline",
            "schedule": "0 6 * * *",
            "sources": [
                {"type": "csv", "path": "data/a.csv"},
                {"type": "json_api", "url": "https://api.example.com/data"},
                {"type": "postgresql", "query": "SELECT * FROM x",
                 "connection": "postgresql://u:p@h/db"},
            ],
            "transforms": [
                {"type": "join", "left": "orders", "right": "customers", "on": "id"},
                {"type": "aggregate", "group_by": ["region"],
                 "metrics": {"revenue": "sum"}},
                {"type": "filter", "condition": "revenue > 0"},
                {"type": "rename", "columns": {"old": "new"}},
                {"type": "derive", "column": "total", "expression": "price * qty"},
            ],
            "sinks": [
                {"type": "csv", "path": "out.csv"},
                {"type": "json", "path": "out.json"},
                {"type": "postgresql", "table": "a.b",
                 "connection": "postgresql://u:p@h/db"},
            ],
        })
    )
    assert cfg["name"] == "full_pipeline"
    assert len(cfg["sources"]) == 3
    assert len(cfg["transforms"]) == 5
    assert len(cfg["sinks"]) == 3


# ── Validation errors ──────────────────────────────────────────────────

def test_missing_required_field():
    """Config without 'name' fails."""
    data = {k: v for k, v in VALID_MINIMAL.items() if k != "name"}
    with pytest.raises(ValueError, match="'name'"):
        load_config(_config_path(data))


def test_empty_sources():
    """Sources array must have at least one item."""
    data = {**VALID_MINIMAL, "sources": []}
    with pytest.raises(ValueError, match="sources"):
        load_config(_config_path(data))


def test_invalid_source_type():
    """Unknown source type fails with clear message."""
    data = {**VALID_MINIMAL, "sources": [{"type": "mysql", "path": "x"}]}
    with pytest.raises(ValueError, match="csv.*json_api.*postgresql"):
        load_config(_config_path(data))


def test_invalid_sink_type():
    """Unknown sink type fails."""
    data = {**VALID_MINIMAL, "sinks": [{"type": "bigquery", "path": "x"}]}
    with pytest.raises(ValueError, match="csv.*json.*postgresql"):
        load_config(_config_path(data))


def test_name_not_snake_case():
    """Non-snake_case name rejected."""
    data = {**VALID_MINIMAL, "name": "My-Pipeline!"}
    with pytest.raises(ValueError, match="name"):
        load_config(_config_path(data))


def test_name_too_short():
    """Single-character name rejected."""
    data = {**VALID_MINIMAL, "name": "a"}
    with pytest.raises(ValueError):
        load_config(_config_path(data))


def test_missing_csv_path():
    """CSV source without path fails."""
    data = {**VALID_MINIMAL, "sources": [{"type": "csv"}]}
    with pytest.raises(ValueError, match="path"):
        load_config(_config_path(data))


def test_missing_pg_query():
    """PostgreSQL source without query fails."""
    data = {
        **VALID_MINIMAL,
        "sources": [
            {"type": "postgresql", "connection": "postgresql://u:p@h/db"}
        ],
    }
    with pytest.raises(ValueError, match="query"):
        load_config(_config_path(data))


def test_missing_pg_connection():
    """PostgreSQL source without connection fails."""
    data = {
        **VALID_MINIMAL,
        "sources": [{"type": "postgresql", "query": "SELECT 1"}],
    }
    with pytest.raises(ValueError, match="connection"):
        load_config(_config_path(data))


# ── File errors ────────────────────────────────────────────────────────

def test_file_not_found():
    """Non-existent path raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_config("/tmp/nonexistent_config_12345.yaml")


def test_bad_extension():
    """Non-YAML extension raises ValueError."""
    data = _write_config(VALID_MINIMAL, suffix=".json")
    with pytest.raises(ValueError, match="Expected .yaml or .yml"):
        load_config(str(data))


def test_empty_file():
    """Empty file raises ValueError."""
    tmp = tempfile.NamedTemporaryFile(suffix=".yaml", delete=False)
    tmp.close()
    with pytest.raises(ValueError, match="Empty"):
        load_config(tmp.name)


def test_invalid_yaml_syntax():
    """Malformed YAML raises ValueError."""
    tmp = tempfile.NamedTemporaryFile(suffix=".yaml", delete=False, mode="w")
    tmp.write("name: [unclosed\n")
    tmp.close()
    with pytest.raises(ValueError, match="Invalid YAML"):
        load_config(tmp.name)


def test_config_is_list_not_dict():
    """Top-level list instead of dict raises ValueError."""
    tmp = tempfile.NamedTemporaryFile(suffix=".yaml", delete=False, mode="w")
    yaml.dump([{"name": "x"}], tmp)
    tmp.close()
    with pytest.raises(ValueError, match="mapping"):
        load_config(tmp.name)


# ── Derived fields ─────────────────────────────────────────────────────

def test_get_source_types():
    """Unique source types returned in order."""
    cfg = {
        "sources": [
            {"type": "csv"},
            {"type": "postgresql"},
            {"type": "csv"},
        ]
    }
    assert get_source_types(cfg) == ["csv", "postgresql"]


def test_get_sink_types():
    """Unique sink types returned."""
    cfg = {"sinks": [{"type": "csv"}, {"type": "json"}]}
    assert get_sink_types(cfg) == ["csv", "json"]


def test_derived_flags_csv_only():
    """Flags reflect CSV-only pipeline."""
    cfg = {
        "sources": [{"type": "csv"}],
        "sinks": [{"type": "csv"}],
    }
    flags = get_derived_flags(cfg)
    assert flags["has_csv_source"] is True
    assert flags["has_json_api_source"] is False
    assert flags["has_postgresql_source"] is False
    assert flags["has_csv_sink"] is True
    assert flags["has_json_sink"] is False
    assert flags["has_postgresql_sink"] is False


def test_derived_flags_mixed():
    """Mixed CSV + PG pipeline."""
    cfg = {
        "sources": [{"type": "csv"}, {"type": "postgresql"}],
        "sinks": [{"type": "postgresql"}],
    }
    flags = get_derived_flags(cfg)
    assert flags["has_csv_source"] is True
    assert flags["has_postgresql_source"] is True
    assert flags["has_postgresql_sink"] is True
