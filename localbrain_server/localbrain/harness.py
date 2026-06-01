import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from .workspace import inspect_workspace


DEFAULT_CONTEXT_FILES = [
    "index.html",
    "styles.css",
    "app.js",
    "calc.py",
    "README.md",
    "package.json",
]


def build_agent_prompt(workspace: str, task: str, files: Optional[List[str]] = None, max_chars: int = 6000) -> Dict[str, Any]:
    workspace_info = inspect_workspace(workspace)
    root = Path(workspace_info["path"])
    selected_files = files or _select_context_files(workspace_info)
    context = read_files_for_context(root, selected_files, max_chars=max_chars)

    system = (
        "Ты coding-agent LocalBrain. Работай как аккуратный senior-разработчик. "
        "Не переписывай проект целиком. Верни короткий план и unified diff. "
        "Если данных недостаточно, явно скажи, какие файлы нужно прочитать."
    )
    user = (
        f"Задача:\n{task}\n\n"
        f"Workspace summary:\n{workspace_info}\n\n"
        "Файлы проекта:\n"
        f"{context}\n\n"
        "Формат ответа:\n"
        "PLAN:\n- ...\n\n"
        "PATCH:\n```diff\n...\n```\n"
    )
    return {
        "workspace": workspace_info,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }


def read_files_for_context(root: Path, files: List[str], max_chars: int) -> str:
    parts = []
    for name in files:
        if not _is_safe_relative_path(name):
            continue
        path = (root / name).resolve()
        if not path.is_file() or not str(path).startswith(str(root)):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        parts.append(f"--- {name} ---\n{text[:max_chars]}")
    return "\n\n".join(parts)


def extract_diff(text: str) -> str:
    fenced = re.search(r"```diff\s*(.*?)```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()

    marker = "PATCH:"
    if marker in text:
        return text.split(marker, 1)[1].strip()
    return ""


def apply_unified_diff(workspace: str, diff: str) -> Dict[str, Any]:
    workspace_info = inspect_workspace(workspace)
    root = Path(workspace_info["path"])
    if not diff.strip():
        raise ValueError("diff is empty")

    check_result = validate_unified_diff(workspace, diff)
    if not check_result["check_ok"]:
        return {
            "applied": False,
            **check_result,
            "status": _git_status(root),
            "diff": _git_diff(root),
        }

    applied = _run_git_with_input(root, ["apply", "--recount"], _normalize_diff(diff))
    if applied.returncode != 0:
        return {
            "applied": False,
            "check_ok": True,
            "error": applied.stderr.strip() or applied.stdout.strip(),
            "status": _git_status(root),
            "diff": _git_diff(root),
        }

    return {
        "applied": True,
        "check_ok": True,
        "error": "",
        "status": _git_status(root),
        "diff": _git_diff(root),
    }


def validate_unified_diff(workspace: str, diff: str) -> Dict[str, Any]:
    workspace_info = inspect_workspace(workspace)
    root = Path(workspace_info["path"])
    if not diff.strip():
        return {"check_ok": False, "error": "diff is empty"}

    check = _run_git_with_input(root, ["apply", "--recount", "--check"], _normalize_diff(diff))
    if check.returncode != 0:
        return {
            "check_ok": False,
            "error": check.stderr.strip() or check.stdout.strip(),
        }
    return {"check_ok": True, "error": ""}



def _select_context_files(workspace_info: Dict[str, Any]) -> List[str]:
    files = list(workspace_info.get("changed_files") or [])
    for name in DEFAULT_CONTEXT_FILES:
        if name not in files and name in workspace_info.get("files_sample", []):
            files.append(name)
    return files[:8]


def _is_safe_relative_path(path: str) -> bool:
    return path and not path.startswith("/") and ".." not in Path(path).parts


def _run_git_with_input(root: Path, args: List[str], stdin: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=str(root),
        input=stdin,
        text=True,
        capture_output=True,
        timeout=20,
        check=False,
    )


def _normalize_diff(diff: str) -> str:
    return diff.rstrip() + "\n"


def _git_status(root: Path) -> str:
    result = subprocess.run(
        ["git", "status", "--short"],
        cwd=str(root),
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    return result.stdout.strip()


def _git_diff(root: Path) -> str:
    result = subprocess.run(
        ["git", "diff", "--"],
        cwd=str(root),
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    return result.stdout
