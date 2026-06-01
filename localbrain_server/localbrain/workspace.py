import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List


IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}


def inspect_workspace(path: str) -> Dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.exists():
        raise ValueError(f"workspace does not exist: {root}")
    if not root.is_dir():
        raise ValueError(f"workspace is not a directory: {root}")

    is_git = _is_git_repo(root)
    files = _list_files(root, limit=500)
    summary: Dict[str, Any] = {
        "path": str(root),
        "is_git": is_git,
        "file_count": len(files),
        "files_sample": files[:30],
        "changed_files": [],
        "changed_file_count": 0,
        "estimated_diff_lines": 0,
    }

    if is_git:
        changed = _git_changed_files(root)
        summary["changed_files"] = changed
        summary["changed_file_count"] = len(changed)
        summary["estimated_diff_lines"] = _git_diff_lines(root)

    return summary


def route_signals_from_workspace(path: str) -> Dict[str, int]:
    info = inspect_workspace(path)
    return {
        "file_count": int(info["changed_file_count"] or info["file_count"]),
        "estimated_diff_lines": int(info["estimated_diff_lines"]),
    }


def _is_git_repo(root: Path) -> bool:
    result = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    return result.returncode == 0 and result.stdout.strip() == "true"


def _git_changed_files(root: Path) -> List[str]:
    result = _run_git(root, ["status", "--short"])
    if result.returncode != 0:
        return []

    changed: List[str] = []
    for line in result.stdout.splitlines():
        name = line[3:].strip()
        if " -> " in name:
            name = name.split(" -> ", 1)[1]
        if name:
            changed.append(name)
    return changed


def _git_diff_lines(root: Path) -> int:
    total = 0
    result = _run_git(root, ["diff", "--numstat"])
    if result.returncode != 0:
        return total

    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        for value in parts[:2]:
            if value.isdigit():
                total += int(value)
    return total


def _list_files(root: Path, limit: int) -> List[str]:
    files: List[str] = []
    for current_root, dirs, names in os.walk(root):
        dirs[:] = [name for name in dirs if name not in IGNORED_DIRS]
        for name in names:
            full_path = Path(current_root) / name
            files.append(str(full_path.relative_to(root)))
            if len(files) >= limit:
                return files
    return files


def _run_git(root: Path, args: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=str(root),
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )

