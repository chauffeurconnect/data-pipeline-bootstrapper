# Data Pipeline Bootstrapper

[![Python](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)](CHANGELOG.md)
<!-- CI badge placeholder — activate after repo CI is configured -->
<!-- [![CI](https://github.com/user/data-pipeline-bootstrapper/actions/workflows/ci.yml/badge.svg)](https://github.com/user/data-pipeline-bootstrapper/actions) -->

**Generate a production-ready ETL pipeline skeleton from a YAML config in under 5 seconds.**

One command. One YAML config. 17 generated files with real, runnable code — extractors, transformers, loaders, tests, Docker, CI, and docs.

**Status:** V1 MVP — BUILD COMPLETE. All tests pass. No secrets. Safety-first by default.

## Demo

<!-- GIF placeholder — record and embed demo.gif here -->
<!-- ![Demo](assets/demo.gif) -->

```
$ cat examples/basic_csv_to_postgres.yaml
$ pipeline-bootstrap examples/basic_csv_to_postgres.yaml
✓ Project generated successfully: customer_analytics
  Files created: 17

$ cd customer_analytics && python -m src.main
🔒 SAFETY MODE: Live API/DB calls are DISABLED
────────────────────────────────────────
PHASE 1: EXTRACT
PHASE 2: TRANSFORM
PHASE 3: LOAD
────────────────────────────────────────
✅ customer_analytics pipeline complete (0.1s)
```

> *Config → Command → 17 files → Running pipeline — all in under 5 seconds.*

*Demo walkthrough, terminal script, and recording guide available in [demo_assets/](https://github.com/user/data-pipeline-bootstrapper/tree/main/demo_assets).*

## Screenshots

<!-- Screenshot placeholder gallery — capture and embed after demo recording -->
<!-- See demo_assets/screenshot_plan.md for the 9-screenshot inventory -->
<!-- ![Screenshot 1 — Config](assets/screenshots/shot01_config.png) -->
<!-- ![Screenshot 2 — Generation](assets/screenshots/shot02_command_output.png) -->
<!-- ... -->

*Screenshot plan: 9 screenshots spec'd in demo_assets/screenshot_plan.md.*

## Quick Start

```bash
# Local development install (from source)
cd data_pipeline_bootstrapper
pip install -e .

# Generate your first pipeline
pipeline-bootstrap examples/basic_csv_to_postgres.yaml
cd customer_analytics && python -m src.main
```

## Why?

| | Manual Setup | Pipeline Bootstrapper |
|---|---|---|
| Time to first pipeline code | 2–4 hours | 5 seconds |
| Logging configured | Maybe — if you remember | ✅ Always — structured JSON |
| Error handling | Usually skipped | ✅ Retry + dead-letter included |
| Docker setup | "I'll add it later" | ✅ Included from start |
| CI pipeline | Days/weeks later | ✅ Included from start |
| Type safety | Optional | ✅ Full mypy coverage |
| Tests | "Tests? It's a pipeline…" | ✅ Pytest skeleton included |
| Secrets safety | Easy to hardcode | 🔒 Env vars only, auto-scanned |

## Features

- **3 source types:** CSV, JSON API, PostgreSQL
- **3 destination types:** CSV, JSON, PostgreSQL
- **5 transform types:** join, aggregate, filter, rename, derive
- **17 generated files** across 6 directories
- **Safety-first:** No live API or database calls by default (`CALL_LIVE_API=false`)
- **Production quality:** structured logging, error handling, Docker, GitHub Actions CI
- **Built-in security test:** `test_no_secrets.py` scans for hardcoded credentials
- **CLI-first:** One command, one config file
- **Python 3.9+**

## Demo Configs

Three example configs in `examples/`:

| Config | Sources | Transforms | Sinks |
|---|---|---|---|
| `basic_csv_to_postgres.yaml` | CSV | filter, aggregate | CSV, PostgreSQL |
| `json_api_to_json.yaml` | JSON API | filter, rename, derive | JSON |
| `postgres_to_csv.yaml` | PostgreSQL | aggregate, filter | CSV |

Generate any of them:

```bash
pipeline-bootstrap examples/basic_csv_to_postgres.yaml
pipeline-bootstrap examples/json_api_to_json.yaml
pipeline-bootstrap examples/postgres_to_csv.yaml
```

## Generated Project Structure

```
<project_name>/
├── src/
│   ├── __init__.py
│   ├── extract.py       # CSV / JSON API / PostgreSQL extractors
│   ├── transform.py     # Transformation logic
│   ├── load.py          # CSV / JSON / PostgreSQL loaders
│   └── main.py          # Pipeline orchestrator
├── tests/
│   ├── test_extract.py
│   ├── test_transform.py
│   ├── test_load.py
│   └── test_no_secrets.py  # Auto-scans for hardcoded credentials
├── config/
│   ├── settings.py
│   └── logging.yaml
├── .github/workflows/
│   └── ci.yml
├── Dockerfile
├── requirements.txt
├── .env.example
└── README.md
```

## Verification

```bash
# Run all checks (generation, compilation, security, CLI)
python3 tests/run_all_checks.py

# Run generator unit tests
python3 tests/run_generator_tests.py
```

## Safety

- **Zero secrets** — all credentials from environment variables
- **Zero live calls by default** — `CALL_LIVE_API=false` blocks API/DB connections
- **Built-in security test** — `test_no_secrets.py` scans generated files for hardcoded passwords, API keys, and tokens

## CLI

```
pipeline-bootstrap CONFIG_PATH [OPTIONS]

Options:
  -o, --output-dir DIR  Output directory (default: .)
  --dry-run             Validate and print file tree, don't create files
  --no-tests            Skip test file generation
  --no-docker           Skip Dockerfile generation
  --no-ci               Skip GitHub Actions CI generation
  --no-airflow          Skip Airflow DAG generation
  -f, --force           Overwrite existing project directory
  --version             Print version
  --help                Print help
```

## Roadmap

**V1 (complete):**
- [x] CSV, JSON API, PostgreSQL sources and sinks
- [x] Join, aggregate, filter, rename, derive transforms
- [x] Docker + GitHub Actions CI
- [x] Structured logging + error handling
- [x] Built-in security test
- [x] Safety mode (no live calls by default)

**V2 (planned):**
- [ ] MySQL, BigQuery, S3 connectors
- [ ] Streaming pipeline support (Kafka, Kinesis)
- [ ] Airflow / Prefect DAG live integration
- [ ] TypeScript output option

*Vote on features in [GitHub Discussions](https://github.com/user/data-pipeline-bootstrapper/discussions) (link after repo creation).*

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and guidelines.

## License

MIT — see [LICENSE](LICENSE) for details.

## Support & Premium

**Love the free version?** The premium version unlocks:
- Priority email support (response within 24 hours)
- Early access to new connector types
- 1 year of updates guaranteed

**[Buy Premium — $29 one-time →][gumroad]** *(link after Gumroad product creation)*

*30-day money-back guarantee. No subscription.*
