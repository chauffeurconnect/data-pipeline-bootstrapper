#!/usr/bin/env python3
"""Final verification script — runs all checks for MVP readiness.

Usage: python3 tests/run_all_checks.py
No external dependencies beyond what the generator already requires.
"""

import os
import sys
import tempfile
import py_compile
from pathlib import Path

# Ensure we can import from src/
PRODUCT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PRODUCT_ROOT / "src"))

import yaml
from pipeline_bootstrapper.generator import generate_project
from pipeline_bootstrapper.cli import build_parser, main

passed = 0
failed = 0
fails: list[str] = []


def write_config(data, suffix=".yaml") -> str:
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False, mode="w")
    yaml.dump(data, tmp)
    tmp.close()
    return tmp.name


def check(name: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  ✓ {name}")
    else:
        failed += 1
        msg = f"  ✗ {name} — {detail}" if detail else f"  ✗ {name}"
        print(msg)
        fails.append(msg)


SIMPLE = {
    "name": "verify_pipeline",
    "sources": [{"type": "csv", "path": "data/test.csv"}],
    "transforms": [{"type": "filter", "condition": "x > 0"}],
    "sinks": [{"type": "csv", "path": "output/out.csv"}],
}

print("Pipeline Bootstrapper — Final Verification")
print("=" * 55)
print()

# 1. Source files compile
print("1. Source Compilation")
all_ok = True
src_dir = PRODUCT_ROOT / "src" / "pipeline_bootstrapper"
for py_file in sorted(src_dir.glob("*.py")):
    try:
        py_compile.compile(str(py_file), doraise=True)
    except py_compile.PyCompileError as e:
        print(f"  ✗ {py_file.name} — {e}")
        all_ok = False
check("All .py files compile", all_ok)
print()

# 2. Config schema loads
print("2. Config Schema")
schema_path = src_dir / "config_schema.json"
check("config_schema.json exists", schema_path.exists())
if schema_path.exists():
    import json
    schema = json.loads(schema_path.read_text())
    check("Valid JSON Schema v7", "$schema" in schema,
          "Missing $schema key")
print()

# 3. Project generation
print("3. Project Generation")
tmpdir = tempfile.mkdtemp()
cfg_path = write_config(SIMPLE)
result = generate_project(cfg_path, tmpdir)
proj = Path(tmpdir) / "verify_pipeline"
check("Generation succeeds", proj.exists())
check("README.md generated", (proj / "README.md").exists())
check("src/extract.py generated", (proj / "src" / "extract.py").exists())
check("requirements.txt generated", (proj / "requirements.txt").exists())
check("src/main.py generated", (proj / "src" / "main.py").exists())
check("tests/test_no_secrets.py generated",
      (proj / "tests" / "test_no_secrets.py").exists())
print(f"  Files: {result.files_created_count}")
print()

# 4. Generated python compiles
print("4. Generated File Compilation")
gen_ok = True
for f in sorted((proj).rglob("*.py")):
    try:
        py_compile.compile(str(f), doraise=True)
    except py_compile.PyCompileError as e:
        print(f"  ✗ {f.name}")
        gen_ok = False
check("All generated files compile", gen_ok)
print()

# 5. No secrets in generated output
print("5. Security — No Hardcoded Secrets")
import re
secrets_found = []
for f in proj.rglob("*.py"):
    content = f.read_text()
    # Check for hardcoded connection strings with real-looking passwords
    if re.search(r'password\s*=\s*["\'](?!change_me|test_|sample_|your_|\$\{|os\.getenv)[^"\']+["\']',
                 content, re.IGNORECASE):
        secrets_found.append(str(f.relative_to(proj)))
check("No hardcoded passwords", len(secrets_found) == 0,
      f"Found in: {', '.join(secrets_found)}")
print()

# 6. CALL_LIVE_API=false is default
print("6. Safety — Live Calls Disabled by Default")
has_safety = False
for f in proj.rglob("*.py"):
    content = f.read_text()
    if 'os.getenv("CALL_LIVE_API", "false")' in content:
        has_safety = True
        break
check("CALL_LIVE_API=false found in generated code", has_safety,
      "No safety gate detected")
print()

# 7. CLI works
print("7. CLI")
parser = build_parser()
help_text = parser.format_help()
check("CLI help text includes 'pipeline-bootstrap'",
      "pipeline-bootstrap" in help_text)
check("--version flag exists", "--version" in help_text)
check("--dry-run flag exists", "--dry-run" in help_text)
print()

# 8. CLI generation
print("8. CLI Generation")
td = tempfile.mkdtemp()
ec = main([write_config(SIMPLE), "-o", td])
check("CLI returns exit code 0", ec == 0, f"Got exit code {ec}")
check("Generated project exists", (Path(td) / "verify_pipeline").exists())
print()

# 9. Demo configs exist
print("9. Demo Configs")
examples_dir = PRODUCT_ROOT / "examples"
for cfg in ["basic_csv_to_postgres.yaml", "json_api_to_json.yaml",
            "postgres_to_csv.yaml"]:
    check(f"  {cfg}", (examples_dir / cfg).exists(),
          "Missing example config")
print()

# 10. Key product files exist
print("10. Product Files")
for f, desc in [
    ("README.md", "Root README"),
    ("pyproject.toml", "Package config"),
    ("MVP_READINESS_REPORT.md", "MVP Readiness Report"),
]:
    check(desc, (PRODUCT_ROOT / f).exists(), f"Missing: {f}")
print()

# ── Summary ──────────────────────────────────────────────────────────
print("=" * 55)
print(f"Results: {passed} passed, {failed} failed, {passed + failed} total")

if failed == 0:
    print()
    print("  ALL CHECKS PASSED ✓")
    print("  The Data Pipeline Bootstrapper MVP is ready.")
    sys.exit(0)
else:
    print()
    print(f"  {failed} CHECK(S) FAILED ✗")
    print("  Fix the above issues before proceeding.")
    sys.exit(1)
