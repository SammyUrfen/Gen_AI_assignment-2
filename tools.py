"""Shared filesystem and shell tools for the terminal AI agent.

The agent calls these helpers to create folders, read and write files, and run
shell commands while keeping the implementation small and testable.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_path(path: str | os.PathLike[str]) -> Path:
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return candidate
    return (PROJECT_ROOT / candidate).resolve()


def create_folder(folder_path: str | os.PathLike[str]) -> str:
    """Create a directory tree if it does not already exist."""

    resolved = _resolve_path(folder_path)
    resolved.mkdir(parents=True, exist_ok=True)
    return f"Created folder: {resolved}"


def create_file(file_path: str | os.PathLike[str], content: str = "") -> str:
    """Create or replace a file with the provided content."""

    resolved = _resolve_path(file_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(content, encoding="utf-8")
    return f"Created file: {resolved}"


def write_to_file(file_path: str | os.PathLike[str], content: str) -> str:
    """Overwrite an existing file, or create it if missing."""

    resolved = _resolve_path(file_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    resolved.write_text(content, encoding="utf-8")
    return f"Wrote file: {resolved}"


def read_file(file_path: str | os.PathLike[str]) -> str:
    """Read a UTF-8 text file from disk."""

    resolved = _resolve_path(file_path)
    return resolved.read_text(encoding="utf-8")


def execute_shell_command(command: str, cwd: str | os.PathLike[str] | None = None) -> str:
    """Run a shell command and return a compact result string."""

    working_directory = _resolve_path(cwd) if cwd else PROJECT_ROOT
    completed = subprocess.run(
        command,
        shell=True,
        cwd=working_directory,
        capture_output=True,
        text=True,
    )

    stdout = completed.stdout.strip()
    stderr = completed.stderr.strip()
    if len(stdout) > 64000:
        stdout = stdout[:64000] + "\n...truncated..."
    if len(stderr) > 8000:
        stderr = stderr[:8000] + "\n...truncated..."

    payload: dict[str, Any] = {
        "command": command,
        "cwd": str(working_directory),
        "returncode": completed.returncode,
        "stdout": stdout,
        "stderr": stderr,
    }
    return str(payload)
