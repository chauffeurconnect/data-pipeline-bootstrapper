"""Tests for generator — project generation, dry-run, force, flags.

Uses standalone runner (no pytest dependency required).
Run with: python3 tests/test_generator.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

# Add src to path
PRODUCT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PRODUCT_ROOT / "src"))

import yaml

from pipeline_bootstrapper.generator import (
    GenerationError,
    generate_project,
    format_summary,
)
from pipeline_bootstrapper.config_loader import load_config

passed = 0
failed = 0


def write_config(data: dict, suffix: str = ".yaml") -> str:
    """Write a dict to a temp YAML file, return path string."""
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False, mode="w")
    yaml.dump(data, tmp)
    tmp.close()
    return tmp.name


def check(desc: str, fn) -> None:
    """Run fn; record pass/fail."""
    global passed, failed
    try:
        fn()
        passed += 1
        print(f"  PASS: {desc}")
    except Exception as e:
        failed += 1
        print(f"  FAIL: {desc} — {e}")


def raises(fn, exc_cls: type[BaseException]) -> bool:
    """Call fn. Return True if exc_cls raised, False if no exception."""
    try:
        fn()
        return False
    except exc_cls:
        return True
    except Exception as e:
        raise AssertionError(
            f"Expected {exc_cls.__name__}, got {type(e).__name__}: {e}"
        )


# ── Test fixtures ───────────────────────────────────────────────────

VALID_CSV = {
    "name": "csv_pipeline",
    "description": "Simple CSV pipeline",
    "sources": [{"type": "csv", "path": "data/input.csv"}],
    "transforms": [
        {"type": "filter", "condition": "status == 'active'"},
        {"type": "aggregate", "group_by": ["region"], "metrics": {"sales": "sum"}},
    ],
    "sinks": [{"type": "csv", "path": "output/report.csv"}],
}

VALID_MIXED = {
    "name": "mixed_pipeline",
    "description": "Mixed sources/sinks pipeline",
    "schedule": "0 6 * * *",
    "sources": [
        {"type": "csv", "path": "data/a.csv"},
        {"type": "postgresql", "query": "SELECT * FROM users", "connection": "postgresql://u:p@h/db"},
    ],
    "transforms": [
        {"type": "join"},
        {"type": "derive", "column": "full_name", "expression": "first + ' ' + last"},
    ],
    "sinks": [
        {"type": "json", "path": "output/data.json"},
        {"type": "postgresql", "table": "public.results", "connection": "postgresql://u:p@h/db"},
    ],
}

VALID_FULL = {
    "name": "full_pipeline",
    "description": "All source and sink types",
    "sources": [
        {"type": "csv", "path": "data/a.csv"},
        {"type": "json_api", "url": "https://api.example.com/v1/data"},
        {"type": "postgresql", "query": "SELECT * FROM events", "connection": {"host": "db", "db": "analytics", "user": "app"}},
    ],
    "transforms": [
        {"type": "join"},
        {"type": "aggregate"},
        {"type": "filter"},
        {"type": "rename"},
        {"type": "derive"},
    ],
    "sinks": [
        {"type": "csv", "path": "output/a.csv"},
        {"type": "json", "path": "output/b.json"},
        {"type": "postgresql", "table": "public.output", "connection": {"host": "db", "db": "analytics", "user": "app"}},
    ],
}

INVALID = {"bad": "config"}


# ── Generation tests ─────────────────────────────────────────────────

print("=== Generator Tests ===\n")


# 1. Basic generation
def test_basic_generation():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        result = generate_project(cfg_path, tmpdir)
        assert result.dry_run is False
        assert result.files_created_count >= 14
        assert result.files_skipped_count == 0
        # Verify files exist on disk
        proj = Path(tmpdir) / "csv_pipeline"
        assert proj.exists()
        assert (proj / "README.md").exists()
        assert (proj / "requirements.txt").exists()
        assert (proj / "src" / "extract.py").exists()
        assert (proj / "src" / "transform.py").exists()
        assert (proj / "src" / "load.py").exists()
        assert (proj / "src" / "main.py").exists()
        assert (proj / "tests" / "test_extract.py").exists()
        assert (proj / ".env.example").exists()
        assert (proj / "Dockerfile").exists()

check("1. basic generation creates all files", test_basic_generation)


# 2. Dry run creates no files
def test_dry_run():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        result = generate_project(cfg_path, tmpdir, dry_run=True)
        assert result.dry_run is True
        assert result.files_created_count == 0
        assert result.files_skipped_count >= 14
        # Verify no files on disk
        proj = Path(tmpdir) / "csv_pipeline"
        assert not proj.exists()

check("2. dry-run creates no files", test_dry_run)


# 3. Force overwrite
def test_force_overwrite():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        proj = Path(tmpdir) / "csv_pipeline"
        proj.mkdir(parents=True)
        sentinel = proj / "old_file.txt"
        sentinel.write_text("old")
        assert sentinel.exists()

        result = generate_project(cfg_path, tmpdir, force=True)
        assert result.dry_run is False
        assert result.files_created_count >= 14
        # Old file gone because force overwrote the directory?
        # It should still be there — we only overwrite generated files
        assert (proj / "README.md").exists()

check("3. force overwrites existing directory", test_force_overwrite)


# 4. No force → error
def test_no_force_error():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        proj = Path(tmpdir) / "csv_pipeline"
        proj.mkdir(parents=True)
        assert raises(
            lambda: generate_project(cfg_path, tmpdir, force=False),
            GenerationError,
        )

check("4. directory exists without force raises GenerationError", test_no_force_error)


# 5. Missing config file
def test_missing_config():
    with tempfile.TemporaryDirectory() as tmpdir:
        assert raises(
            lambda: generate_project("/tmp/nonexistent_abc_789.yaml", tmpdir),
            FileNotFoundError,
        )

check("5. missing config raises FileNotFoundError", test_missing_config)


# 6. Invalid config
def test_invalid_config():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(INVALID)
        assert raises(
            lambda: generate_project(cfg_path, tmpdir),
            ValueError,
        )

check("6. invalid config raises ValueError", test_invalid_config)


# 7. --no-tests skips test files
def test_no_tests():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        result = generate_project(cfg_path, tmpdir, include_tests=False)
        assert result.dry_run is False
        proj = Path(tmpdir) / "csv_pipeline"
        assert not (proj / "tests").exists()
        # But src/ should still exist
        assert (proj / "src" / "extract.py").exists()

check("7. --no-tests skips test directory", test_no_tests)


# 8. --no-docker skips Dockerfile
def test_no_docker():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        result = generate_project(cfg_path, tmpdir, include_docker=False)
        proj = Path(tmpdir) / "csv_pipeline"
        assert not (proj / "Dockerfile").exists()
        assert (proj / "README.md").exists()

check("8. --no-docker skips Dockerfile", test_no_docker)


# 9. --no-ci skips CI
def test_no_ci():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        result = generate_project(cfg_path, tmpdir, include_ci=False)
        proj = Path(tmpdir) / "csv_pipeline"
        assert not (proj / ".github").exists()
        assert (proj / "src").exists()

check("9. --no-ci skips .github/workflows", test_no_ci)


# 10. Mixed pipeline — correct imports in generated files
def test_mixed_pipeline():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_MIXED)
        result = generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "mixed_pipeline"

        # requirements.txt should include pg deps
        reqs = (proj / "requirements.txt").read_text()
        assert "sqlalchemy" in reqs
        assert "psycopg2" in reqs

        # extract.py should have postgresql extractor
        extract = (proj / "src" / "extract.py").read_text()
        assert "extract_postgresql" in extract
        assert "extract_csv" in extract

        # load.py should have json and pg loaders
        load_src = (proj / "src" / "load.py").read_text()
        assert "load_json" in load_src
        assert "load_postgresql" in load_src

check("10. mixed pipeline has correct imports and functions", test_mixed_pipeline)


# 11. File content not empty
def test_content_not_empty():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "csv_pipeline"
        for py_file in proj.rglob("*.py"):
            content = py_file.read_text()
            assert len(content) > 20, f"{py_file.name} is too short ({len(content)} chars)"
        assert len((proj / "README.md").read_text()) > 100
        assert len((proj / "requirements.txt").read_text()) > 50

check("11. generated files have meaningful content", test_content_not_empty)


# 12. format_summary produces output
def test_format_summary():
    assert len(format_summary) > 0  # function exists

check("12. format_summary is importable", test_format_summary)


# 13. Full pipeline — all 3 source types
def test_full_pipeline_sources():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_FULL)
        result = generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "full_pipeline"
        extract = (proj / "src" / "extract.py").read_text()
        assert "extract_csv" in extract
        assert "extract_json_api" in extract
        assert "extract_postgresql" in extract

check("13. full pipeline has all 3 source extractors", test_full_pipeline_sources)


# 14. Full pipeline — all 3 sink types
def test_full_pipeline_sinks():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_FULL)
        result = generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "full_pipeline"
        load_src = (proj / "src" / "load.py").read_text()
        assert "load_csv" in load_src
        assert "load_json" in load_src
        assert "load_postgresql" in load_src

check("14. full pipeline has all 3 sink loaders", test_full_pipeline_sinks)


# 15. .env.example has DB vars when PG present
def test_env_has_pg_vars():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_MIXED)
        generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "mixed_pipeline"
        env = (proj / ".env.example").read_text()
        assert "DB_HOST" in env
        assert "DB_PASSWORD" in env

check("15. .env.example includes PG vars when postgresql used", test_env_has_pg_vars)


# 16. .env.example omits DB vars when no PG
def test_env_no_pg_vars():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "csv_pipeline"
        env = (proj / ".env.example").read_text()
        assert "DB_HOST" not in env

check("16. .env.example omits PG vars when no postgresql", test_env_no_pg_vars)


# 17. Generated python files are syntactically valid
def test_python_syntax():
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_FULL)
        generate_project(cfg_path, tmpdir)
        proj = Path(tmpdir) / "full_pipeline"
        for py_file in proj.rglob("*.py"):
            # py_compile each file
            import py_compile
            try:
                py_compile.compile(str(py_file), doraise=True)
            except py_compile.PyCompileError as e:
                raise AssertionError(f"Syntax error in {py_file.name}: {e}")

check("17. all generated .py files compile without syntax errors", test_python_syntax)


# 18. CLI integration — generation via main()
def test_cli_generation():
    from pipeline_bootstrapper.cli import main
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        exit_code = main([cfg_path, "-o", tmpdir])
        assert exit_code == 0
        proj = Path(tmpdir) / "csv_pipeline"
        assert proj.exists()
        assert (proj / "README.md").exists()

check("18. CLI main() generates project and returns 0", test_cli_generation)


# 19. CLI --dry-run returns 0, no files
def test_cli_dry_run():
    from pipeline_bootstrapper.cli import main
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        exit_code = main([cfg_path, "-o", tmpdir, "--dry-run"])
        assert exit_code == 0
        proj = Path(tmpdir) / "csv_pipeline"
        assert not proj.exists()

check("19. CLI --dry-run returns 0, no files created", test_cli_dry_run)


# 20. CLI exits 2 on directory exists
def test_cli_existing_dir():
    from pipeline_bootstrapper.cli import main
    with tempfile.TemporaryDirectory() as tmpdir:
        cfg_path = write_config(VALID_CSV)
        proj = Path(tmpdir) / "csv_pipeline"
        proj.mkdir()
        exit_code = main([cfg_path, "-o", tmpdir])
        assert exit_code == 2

check("20. CLI exits 2 when directory exists without --force", test_cli_existing_dir)


# ── Summary ─────────────────────────────────────────────────────────

print(f"\n{'='*50}")
print(f"Results: {passed} passed, {failed} failed, {passed + failed} total")
if failed == 0:
    print("ALL GENERATOR TESTS PASSED ✓")
else:
    print(f"{failed} TEST(S) FAILED ✗")
    sys.exit(1)
