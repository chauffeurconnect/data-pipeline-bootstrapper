"""Project generator for Data Pipeline Bootstrapper.

Orchestrates template rendering and file/directory creation.
Refuses overwrite without --force. Supports --dry-run.

No network calls. No database connections. No external actions.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from pipeline_bootstrapper.config_loader import load_config
from pipeline_bootstrapper.templates import (
    CATEGORY_CI,
    CATEGORY_DOCKER,
    CATEGORY_TESTS,
    FileTemplate,
    get_templates,
)


class GenerationResult:
    """Immutable summary of a generation run."""

    __slots__ = ("project_dir", "files_created", "files_skipped", "dry_run")

    def __init__(
        self,
        project_dir: Path,
        files_created: list[str],
        files_skipped: list[str],
        dry_run: bool = False,
    ) -> None:
        self.project_dir = project_dir
        self.files_created = list(files_created)
        self.files_skipped = list(files_skipped)
        self.dry_run = dry_run

    @property
    def total_files(self) -> int:
        return len(self.files_created) + len(self.files_skipped)

    @property
    def files_created_count(self) -> int:
        return len(self.files_created)

    @property
    def files_skipped_count(self) -> int:
        return len(self.files_skipped)


class GenerationError(Exception):
    """Raised when generation cannot proceed (e.g., directory exists without --force)."""

    def __init__(self, message: str, exit_code: int = 2) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def _filter_templates(
    templates: list[FileTemplate],
    *,
    include_tests: bool = True,
    include_docker: bool = True,
    include_ci: bool = True,
) -> list[FileTemplate]:
    """Filter templates by category flags."""
    if include_tests and include_docker and include_ci:
        return list(templates)

    def keep(t: FileTemplate) -> bool:
        if not include_tests and t.category == CATEGORY_TESTS:
            return False
        if not include_docker and t.category == CATEGORY_DOCKER:
            return False
        if not include_ci and t.category == CATEGORY_CI:
            return False
        return True

    return [t for t in templates if keep(t)]


def generate_project(
    config_path: str | Path,
    output_dir: str | Path = ".",
    *,
    dry_run: bool = False,
    force: bool = False,
    include_tests: bool = True,
    include_docker: bool = True,
    include_ci: bool = True,
) -> GenerationResult:
    """Generate a complete ETL pipeline project from a YAML config.

    Args:
        config_path: Path to the YAML config file.
        output_dir: Directory to create the project folder in.
        dry_run: Validate config and show file tree, don't write files.
        force: Overwrite existing project directory.
        include_tests: Include test/ directory and test files.
        include_docker: Include Dockerfile.
        include_ci: Include .github/workflows/ci.yml.

    Returns:
        GenerationResult summarizing what was created/skipped.

    Raises:
        GenerationError: If directory exists without --force.
        FileNotFoundError: If config_path doesn't exist.
        ValueError: If config fails validation.
    """
    # ── Load config ───────────────────────────────────────────────
    config = load_config(config_path)
    project_name = config["name"]
    output_dir = Path(output_dir).expanduser().resolve()
    project_dir = output_dir / project_name

    # ── Get templates ─────────────────────────────────────────────
    all_templates = get_templates(config)
    templates = _filter_templates(
        all_templates,
        include_tests=include_tests,
        include_docker=include_docker,
        include_ci=include_ci,
    )

    # ── Check for existing directory ──────────────────────────────
    if project_dir.exists() and not force and not dry_run:
        raise GenerationError(
            f"Directory already exists: {project_dir}\n"
            "Use --force (-f) to overwrite.",
            exit_code=2,
        )

    # ── Dry run: print tree, don't create files ───────────────────
    if dry_run:
        _print_dry_run_summary(config, project_dir, templates)
        return GenerationResult(
            project_dir=project_dir,
            files_created=[],
            files_skipped=[t.relative_path for t in templates],
            dry_run=True,
        )

    # ── Create directories ────────────────────────────────────────
    # Collect all unique parent directories needed
    dirs_to_create: set[Path] = set()
    for t in templates:
        full_path = project_dir / t.relative_path
        dirs_to_create.add(full_path.parent)

    for d in sorted(dirs_to_create):
        d.mkdir(parents=True, exist_ok=True)

    # ── Write files ───────────────────────────────────────────────
    files_created: list[str] = []
    for t in templates:
        full_path = project_dir / t.relative_path
        content = t.content_fn(config)
        full_path.write_text(content)
        files_created.append(t.relative_path)

    return GenerationResult(
        project_dir=project_dir,
        files_created=files_created,
        files_skipped=[],
        dry_run=False,
    )


def _print_dry_run_summary(
    config: dict[str, Any],
    project_dir: Path,
    templates: list[FileTemplate],
) -> None:
    """Print a dry-run summary showing what would be created."""
    print(f"\n  [DRY RUN] — would create project: {project_dir}")
    print(f"  Files that would be generated:")
    for t in templates:
        print(f"    {t.relative_path}")
    print(f"  Total: {len(templates)} file(s) in {project_dir}")
    print(f"  No files were written.")


def format_summary(result: GenerationResult) -> str:
    """Produce a human-readable summary of the generation result."""
    lines = [
        f"✓ Project generated successfully: {result.project_dir}",
    ]

    if result.dry_run:
        lines.append("  Mode: DRY RUN — no files written")
    else:
        by_dir: dict[str, list[str]] = {}
        for f in result.files_created:
            parent = str(Path(f).parent) if "/" in f or "\\" in f else "."
            by_dir.setdefault(parent, []).append(Path(f).name)

        lines.append(f"  Files created: {result.files_created_count}")

        # Group by directory
        order = ["src", "tests", "config", ".github/workflows", "."]
        for d in order:
            if d in by_dir:
                for fname in by_dir[d]:
                    lines.append(f"    {d}/{fname}" if d != "." else f"    {fname}")

        # Any remaining dirs
        for d, files in sorted(by_dir.items()):
            if d not in order:
                for fname in files:
                    lines.append(f"    {d}/{fname}")

    if result.files_skipped:
        lines.append(f"  Skipped: {result.files_skipped_count}")
        for f in result.files_skipped:
            lines.append(f"    {f}")

    return "\n".join(lines)
