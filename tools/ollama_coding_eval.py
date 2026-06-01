#!/usr/bin/env python3
import argparse
import json
import time
from pathlib import Path
from urllib import request


DEFAULT_MODELS = [
    "qwen2.5-coder:7b",
    "qwen2.5-coder:14b",
    "qwen3-coder:30b",
]


def read_context(workspace: Path, files: list[str], max_chars: int) -> str:
    parts = []
    for name in files:
        path = workspace / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        parts.append(f"--- {name} ---\n{text[:max_chars]}")
    return "\n\n".join(parts)


def call_ollama(model: str, prompt: str, num_predict: int) -> dict:
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"num_predict": num_predict},
    }
    req = request.Request(
        "http://localhost:11434/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    started = time.perf_counter()
    with request.urlopen(req, timeout=300) as response:
        result = json.loads(response.read().decode("utf-8"))
    wall = time.perf_counter() - started

    eval_count = result.get("eval_count") or 0
    eval_duration = (result.get("eval_duration") or 0) / 1e9
    return {
        "model": model,
        "wall_seconds": round(wall, 2),
        "load_seconds": round((result.get("load_duration") or 0) / 1e9, 2),
        "prompt_seconds": round((result.get("prompt_eval_duration") or 0) / 1e9, 2),
        "tokens": eval_count,
        "tokens_per_second": round(eval_count / eval_duration, 1) if eval_duration else 0,
        "answer": result.get("message", {}).get("content", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a small coding eval against Ollama models.")
    parser.add_argument("--workspace", default="sandbox", help="Workspace directory to include as context.")
    parser.add_argument("--models", nargs="*", default=DEFAULT_MODELS, help="Ollama model names.")
    parser.add_argument("--num-predict", type=int, default=350)
    parser.add_argument("--max-chars", type=int, default=5000)
    parser.add_argument(
        "--prompt",
        default=(
            "Ты coding-agent. Посмотри проект ниже. "
            "Предложи одно практичное улучшение и дай короткий diff-план без полного переписывания файлов."
        ),
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    context = read_context(workspace, ["index.html", "styles.css", "app.js", "calc.py"], args.max_chars)
    prompt = f"{args.prompt}\n\n{context}"

    for model in args.models:
        print(f"\n=== {model} ===", flush=True)
        try:
            result = call_ollama(model, prompt, args.num_predict)
        except Exception as exc:
            print(f"ERROR: {type(exc).__name__}: {exc}", flush=True)
            continue

        metrics = {key: value for key, value in result.items() if key != "answer"}
        print(json.dumps(metrics, ensure_ascii=False, indent=2), flush=True)
        print(result["answer"].strip(), flush=True)


if __name__ == "__main__":
    main()
