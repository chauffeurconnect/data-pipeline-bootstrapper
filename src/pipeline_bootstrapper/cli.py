"""CLI entry point for Data Pipeline Bootstrapper.

Usage:
    pipeline-bootstrap CONFIG_PATH [OPTIONS]

No network calls. No database connections. No external actions.
"""

import argparse
import sys
from pathlib import Path

from pipeline_bootstrapper import __version__
from pipeline_bootstrapper.generator import (
    GenerationError,
    generate_project,
    format_summary,
)


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="pipeline-bootstrap",
        description=(
            "Generate a production-ready ETL pipeline skeleton from a "
            "YAML config file."
        ),
    )

    parser.add_argument(
        "config",
        help="Path to YAML config file",
    )

    parser.add_argument(
        "-o", "--output-dir",
        default=".",
        help="Directory to write the generated project (default: .)",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate config and print summary; do not create files.",
    )

    parser.add_argument(
        "--no-tests",
        action="store_true",
        help="Skip test file generation.",
    )

    parser.add_argument(
        "--no-docker",
        action="store_true",
        help="Skip Dockerfile and docker-compose generation.",
    )

    parser.add_argument(
        "--no-ci",
        action="store_true",
        help="Skip GitHub Actions CI generation.",
    )

    parser.add_argument(
        "--no-airflow",
        action="store_true",
        help="Skip Airflow DAG generation.",
    )

    parser.add_argument(
        "-f", "--force",
        action="store_true",
        help="Overwrite an existing project directory.",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"pipeline-bootstrap {__version__}",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns exit code (0-3)."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        result = generate_project(
            config_path=args.config,
            output_dir=args.output_dir,
            dry_run=args.dry_run,
            force=args.force,
            include_tests=not args.no_tests,
            include_docker=not args.no_docker,
            include_ci=not args.no_ci,
        )
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    except GenerationError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return e.exit_code
    except Exception as e:
        print(f"ERROR: Unexpected error: {e}", file=sys.stderr)
        return 3

    print(format_summary(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
