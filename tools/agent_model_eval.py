#!/usr/bin/env python3
import argparse
import json
import sys
import time
from pathlib import Path
from urllib import request


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "localbrain_server"))

from localbrain.harness import build_agent_prompt, extract_diff, validate_unified_diff  # noqa: E402


DEFAULT_MODELS = [
    "qwen2.5-coder:7b",
    "qwen2.5-coder:14b",
    "qwen3-coder:30b",
]


def chat(model: str, messages: list[dict[str, str]], num_predict: int) -> dict:
    payload = {
        "model": model,
        "messages": messages,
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
    with request.urlopen(req, timeout=600) as response:
        result = json.loads(response.read().decode("utf-8"))
    wall = time.perf_counter() - started
    eval_count = result.get("eval_count") or 0
    eval_duration = (result.get("eval_duration") or 0) / 1e9
    return {
        "wall_seconds": round(wall, 2),
        "load_seconds": round((result.get("load_duration") or 0) / 1e9, 2),
        "prompt_seconds": round((result.get("prompt_eval_duration") or 0) / 1e9, 2),
        "tokens": eval_count,
        "tokens_per_second": round(eval_count / eval_duration, 1) if eval_duration else 0,
        "answer": result.get("message", {}).get("content", ""),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare local models on one agentic coding task.")
    parser.add_argument("--workspace", default=str(ROOT / "sandbox"))
    parser.add_argument("--models", nargs="*", default=DEFAULT_MODELS)
    parser.add_argument("--num-predict", type=int, default=1200)
    parser.add_argument(
        "--task",
        default="Добавь историю последних вычислений в веб-калькулятор. Не переписывай проект целиком, предложи минимальный diff.",
    )
    args = parser.parse_args()

    prompt = build_agent_prompt(
        args.workspace,
        args.task,
        files=["index.html", "styles.css", "app.js"],
        max_chars=8000,
    )

    for model in args.models:
        print(f"\n=== {model} ===", flush=True)
        result = chat(model, prompt["messages"], args.num_predict)
        diff = extract_diff(result["answer"])
        validation = validate_unified_diff(args.workspace, diff) if diff else {"check_ok": False, "error": "no diff"}
        metrics = {k: v for k, v in result.items() if k != "answer"}
        print(json.dumps({**metrics, "has_diff": bool(diff), **validation}, ensure_ascii=False, indent=2))
        print(result["answer"][:1600].strip())


if __name__ == "__main__":
    main()
