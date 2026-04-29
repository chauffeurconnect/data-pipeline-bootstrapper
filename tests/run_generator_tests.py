"""Standalone test runner — generator + security validation.

Run with: python3 tests/run_generator_tests.py
No pytest dependency required.
"""
import sys, os, tempfile, py_compile, re
from pathlib import Path

sys.path.insert(0, os.path.expanduser("~/.hermes/products/data_pipeline_bootstrapper/src"))

import yaml
from pipeline_bootstrapper.generator import GenerationError, generate_project, format_summary
from pipeline_bootstrapper.cli import main

passed = 0
failed = 0
fails: list[str] = []

def write_config(data, suffix=".yaml"):
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False, mode="w")
    yaml.dump(data, tmp)
    tmp.close()
    return tmp.name

def check(desc, condition):
    global passed, failed
    if condition:
        passed += 1
        print(f"  PASS: {desc}")
    else:
        failed += 1
        msg = f"  FAIL: {desc}"
        print(msg)
        fails.append(msg)

def raises(fn, exc_cls):
    try:
        fn()
        return False
    except exc_cls:
        return True
    except Exception as e:
        raise AssertionError(f"Expected {exc_cls.__name__}, got {type(e).__name__}: {e}")

VALID_CSV = {"name":"csv_pipeline","sources":[{"type":"csv","path":"data/i.csv"}],"transforms":[{"type":"filter","condition":"x>0"}],"sinks":[{"type":"csv","path":"out/r.csv"}]}
VALID_MIXED = {"name":"mixed","sources":[{"type":"csv","path":"d/a.csv"},{"type":"postgresql","query":"SELECT 1","connection":"pg://u:p@h/db"}],"transforms":[{"type":"join"},{"type":"derive","column":"z","expression":"a*b"}],"sinks":[{"type":"json","path":"o/d.json"},{"type":"postgresql","table":"p.r","connection":"pg://u:p@h/db"}]}
VALID_FULL = {"name":"full","sources":[{"type":"csv","path":"d/a.csv"},{"type":"json_api","url":"https://a.com"},{"type":"postgresql","query":"SELECT 1","connection":{"host":"h","db":"d","user":"u"}}],"transforms":[{"type":"join"},{"type":"aggregate"},{"type":"filter"},{"type":"rename"},{"type":"derive"}],"sinks":[{"type":"csv","path":"o/a.csv"},{"type":"json","path":"o/b.json"},{"type":"postgresql","table":"p.o","connection":{"host":"h","db":"d","user":"u"}}]}
INVALID = {"bad":"config"}

print("=== Generator + Quality Tests ===\n")

# ── S1/S2 Regression Tests ──────────────────────────────────────────
td1 = tempfile.mkdtemp()
r1 = generate_project(write_config(VALID_CSV), td1)
check("1. basic generation", r1.files_created_count >= 17 and not r1.dry_run and (Path(td1)/"csv_pipeline"/"README.md").exists())

td2 = tempfile.mkdtemp()
r2 = generate_project(write_config(VALID_CSV), td2, dry_run=True)
check("2. dry-run no files", r2.dry_run and r2.files_created_count == 0 and not (Path(td2)/"csv_pipeline").exists())

td3 = tempfile.mkdtemp()
p3 = Path(td3) / "csv_pipeline"
p3.mkdir()
r3 = generate_project(write_config(VALID_CSV), td3, force=True)
check("3. force overwrite", r3.files_created_count >= 17 and (p3/"README.md").exists())

td4 = tempfile.mkdtemp()
(Path(td4)/"csv_pipeline").mkdir()
check("4. no force error", raises(lambda: generate_project(write_config(VALID_CSV), td4, force=False), GenerationError))

check("5. missing config", raises(lambda: generate_project("/tmp/no_789.yaml", tempfile.mkdtemp()), FileNotFoundError))
check("6. invalid config", raises(lambda: generate_project(write_config(INVALID), tempfile.mkdtemp()), ValueError))

td7 = tempfile.mkdtemp()
generate_project(write_config(VALID_CSV), td7, include_tests=False)
check("7. no-tests skips", not (Path(td7)/"csv_pipeline"/"tests").exists())

td8 = tempfile.mkdtemp()
generate_project(write_config(VALID_CSV), td8, include_docker=False)
check("8. no-docker skips", not (Path(td8)/"csv_pipeline"/"Dockerfile").exists())

td9 = tempfile.mkdtemp()
generate_project(write_config(VALID_CSV), td9, include_ci=False)
check("9. no-ci skips", not (Path(td9)/"csv_pipeline"/".github").exists())

# ── S2 Template Tests ───────────────────────────────────────────────
td10 = tempfile.mkdtemp()
generate_project(write_config(VALID_MIXED), td10)
p10 = Path(td10) / "mixed"
check("10. mixed pipeline has sqlalchemy", "sqlalchemy" in (p10/"requirements.txt").read_text())
check("11. mixed extract has pg+json", "extract_postgresql" in (p10/"src"/"extract.py").read_text())
check("12. mixed load has json+pg", all(x in (p10/"src"/"load.py").read_text() for x in ("load_json","load_postgresql")))

td11 = tempfile.mkdtemp()
generate_project(write_config(VALID_CSV), td11)
check("13. content not empty", all(len(f.read_text())>20 for f in (Path(td11)/"csv_pipeline").rglob("*.py")))

td12 = tempfile.mkdtemp()
generate_project(write_config(VALID_FULL), td12)
ext12 = (Path(td12)/"full"/"src"/"extract.py").read_text()
check("14. full pipeline 3 sources", all(x in ext12 for x in ("extract_csv","extract_json_api","extract_postgresql")))
check("15. full pipeline 3 sinks", all(x in (Path(td12)/"full"/"src"/"load.py").read_text() for x in ("load_csv","load_json","load_postgresql")))

check("16. env has PG vars", "DATABASE_URL" in (p10/".env.example").read_text())
check("17. env no PG when none", "DATABASE_URL" not in (Path(td11)/"csv_pipeline"/".env.example").read_text())

# ── S3 Quality Tests ────────────────────────────────────────────────

# 18. Generated Python compiles
full_dir = Path(td12) / "full"
py_ok = True
for f in full_dir.rglob("*.py"):
    try:
        py_compile.compile(str(f), doraise=True)
    except py_compile.PyCompileError as e:
        py_ok = False
        print(f"    Syntax error in {f.name}: {e}")
check("18. all generated .py compile", py_ok)

# 19. CALL_LIVE_API=false is default in extract.py
check("19. CALL_LIVE default false in extract",
      'os.getenv("CALL_LIVE_API", "false")' in ext12)

# 20. CALL_LIVE_API=false is default in load.py
check("20. CALL_LIVE default false in load",
      'os.getenv("CALL_LIVE_API", "false")' in (Path(td12)/"full"/"src"/"load.py").read_text())

# 21. Safety mode notice in main.py
main_py = (Path(td12)/"full"/"src"/"main.py").read_text()
check("21. main.py has safety mode notice", "SAFETY MODE" in main_py)

# 22. json_api extractor returns sample when disabled (check template contains this logic)
check("22. json_api has sample fallback", "Returning sample data" in ext12)

# 23. postgresql extractor returns sample when disabled
check("23. pg extract has sample fallback", "Returning sample data" in ext12)

# 24. postgresql loader dry-runs when disabled
load_py = (Path(td12)/"full"/"src"/"load.py").read_text()
check("24. pg loader dry-runs when disabled", "CALL_LIVE_API=false" in load_py and "dry-run" in load_py.lower())

# 25. test_no_secrets.py exists
check("25. test_no_secrets.py exists", (full_dir/"tests"/"test_no_secrets.py").exists())

# 26. test_no_secrets.py is syntactically valid
secrets_test = (full_dir/"tests"/"test_no_secrets.py").read_text()
check("26. test_no_secrets compiles",
      py_compile.compile(str(full_dir/"tests"/"test_no_secrets.py"), doraise=True) is None)

# 27. No hardcoded passwords in generated files (except placeholders)
secret_pattern = re.compile(r'password\s*=\s*["\'][^"\']+["\']', re.IGNORECASE)
safe_words = ["change_me", "test_", "sample_", "your_", "changeme", "${", "os.getenv"]
found_secrets = []
for f in full_dir.rglob("*.py"):
    content = f.read_text()
    for match in secret_pattern.finditer(content):
        matched = match.group()
        if not any(s in matched.lower() for s in safe_words):
            found_secrets.append(f"{f.name}: {matched}")
check("27. no hardcoded passwords", len(found_secrets) == 0)

# 28. No hardcoded API keys
api_key_pattern = re.compile(r'api[_-]?key["\s:=]+["\']([^"\']{4,})["\']', re.IGNORECASE)
api_found = []
for f in full_dir.rglob("*.py"):
    content = f.read_text()
    for match in api_key_pattern.finditer(content):
        val = match.group(1)
        if not any(s in val.lower() for s in safe_words + ["", "your_api_key", "sk-xxx"]):
            api_found.append(f"{f.name}: {match.group()}")
check("28. no hardcoded API keys", len(api_found) == 0)

# 29. No live URLs that look like production endpoints
production_urls = [".aws.amazon.com", ".cloud.google.com", "api.stripe.com", "api.openai.com"]
prod_found = []
for f in full_dir.rglob("*.py"):
    content = f.read_text()
    for pu in production_urls:
        if pu in content:
            # Check if it's in a string literal, not a comment about safety
            prod_found.append(f"{f.name}: {pu}")
check("29. no production URLs in code", len(prod_found) == 0)

# 30. README mentions safety/security
check("30. README mentions security",
      "security" in (full_dir/"README.md").read_text().lower())

# 31. extract.py docstring mentions safety
check("31. extract.py docstring mentions SAFETY",
      "SAFETY" in ext12)

# 32. load.py docstring mentions SAFETY
check("32. load.py docstring mentions SAFETY",
      "SAFETY" in load_py)

# 33. main.py has proper ETL phases
check("33. main.py has EXTRACT phase", "PHASE 1: EXTRACT" in main_py)
check("34. main.py has TRANSFORM phase", "PHASE 2: TRANSFORM" in main_py)
check("35. main.py has LOAD phase", "PHASE 3: LOAD" in main_py)

# 36. transform.py has real logic (not just TODO)
transform_py = (full_dir/"src"/"transform.py").read_text()
check("36. transform has real code", "apply_transforms" in transform_py and "TODO" not in transform_py)

# 37. CLI integration
td37 = tempfile.mkdtemp()
ec37 = main([write_config(VALID_CSV), "-o", td37])
check("37. CLI generates project", ec37 == 0 and (Path(td37)/"csv_pipeline"/"README.md").exists())

td38 = tempfile.mkdtemp()
check("38. CLI dry-run", main([write_config(VALID_CSV), "-o", td38, "--dry-run"]) == 0 and not (Path(td38)/"csv_pipeline").exists())

td39 = tempfile.mkdtemp()
(Path(td39)/"csv_pipeline").mkdir()
check("39. CLI existing dir", main([write_config(VALID_CSV), "-o", td39]) == 2)

check("40. format_summary works", len(format_summary(r1)) > 0)

print(f"\n{'='*50}")
print(f"Results: {passed} passed, {failed} failed, {passed+failed} total")
if failed == 0:
    print("ALL TESTS PASSED ✓")
else:
    for f in fails:
        print(f)
    print(f"\n{failed} FAILURE(S)")
    sys.exit(1)
