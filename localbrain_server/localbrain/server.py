import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Tuple
from urllib.parse import parse_qs, urlparse

from .config import settings
from .harness import apply_unified_diff, build_agent_prompt, extract_diff
from .ollama import OllamaClient
from .router import decide_route
from .storage import RunStore
from .workspace import inspect_workspace, route_signals_from_workspace


ollama = OllamaClient(settings.ollama_url)
store = RunStore(settings.db_path)


class LocalBrainHandler(BaseHTTPRequestHandler):
    server_version = "LocalBrain/0.1"

    def do_GET(self) -> None:
        path, query = self._path_and_query()
        try:
            if path == "/health":
                self._json({"ok": True, "ollama": ollama.health(), "ollama_url": settings.ollama_url})
            elif path == "/models":
                self._json({"models": ollama.models(), "default_model": settings.default_model})
            elif path == "/runs":
                limit = int(query.get("limit", ["20"])[0])
                self._json({"runs": store.list_runs(limit=limit)})
            else:
                self._json({"error": "not found"}, status=404)
        except Exception as exc:
            self._json({"error": str(exc)}, status=500)

    def do_POST(self) -> None:
        path, _query = self._path_and_query()
        try:
            payload = self._read_json()
            if path == "/route":
                decision = self._decision(payload)
                self._json(decision.__dict__)
            elif path == "/workspace/inspect":
                self._workspace_inspect(payload)
            elif path == "/chat":
                self._chat(payload)
            elif path == "/task":
                self._task(payload)
            elif path == "/agent/propose":
                self._agent_propose(payload)
            elif path == "/agent/apply":
                self._agent_apply(payload)
            else:
                self._json({"error": "not found"}, status=404)
        except Exception as exc:
            self._json({"error": str(exc)}, status=500)

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _workspace_inspect(self, payload: Dict[str, Any]) -> None:
        workspace = str(payload.get("workspace", ""))
        if not workspace:
            self._json({"error": "workspace is required"}, status=400)
            return
        self._json({"workspace": inspect_workspace(workspace)})

    def _chat(self, payload: Dict[str, Any]) -> None:
        text = str(payload.get("input", ""))
        if not text:
            self._json({"error": "input is required"}, status=400)
            return

        decision = self._decision(payload)
        messages = payload.get("messages") or [{"role": "user", "content": text}]
        result = ollama.chat(decision.model, messages)
        answer = result.get("message", {}).get("content", "")
        run_id = store.add_run("chat", text, decision.route, decision.model, answer, {"decision": decision.__dict__})
        self._json({"run_id": run_id, "decision": decision.__dict__, "answer": answer})

    def _task(self, payload: Dict[str, Any]) -> None:
        text = str(payload.get("input", ""))
        if not text:
            self._json({"error": "input is required"}, status=400)
            return

        decision = self._decision(payload)
        workspace_info = None
        if payload.get("workspace"):
            workspace_info = inspect_workspace(str(payload["workspace"]))

        system = (
            "Ты локальный помощник LocalBrain. Ответь кратко и практично. "
            "Если задача про код, сначала предложи маленький проверяемый шаг."
        )
        user_content = text
        if workspace_info:
            user_content = f"{text}\n\nWorkspace summary:\n{json.dumps(workspace_info, ensure_ascii=False, indent=2)}"

        result = ollama.chat(
            decision.model,
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
        )
        answer = result.get("message", {}).get("content", "")
        meta = {"decision": decision.__dict__}
        if workspace_info:
            meta["workspace"] = workspace_info
        run_id = store.add_run("task", text, decision.route, decision.model, answer, meta)
        self._json({"run_id": run_id, "decision": decision.__dict__, "workspace": workspace_info, "answer": answer})

    def _agent_propose(self, payload: Dict[str, Any]) -> None:
        task = str(payload.get("task") or payload.get("input") or "")
        workspace = str(payload.get("workspace", ""))
        if not task:
            self._json({"error": "task is required"}, status=400)
            return
        if not workspace:
            self._json({"error": "workspace is required"}, status=400)
            return

        model = str(payload.get("model") or settings.default_model)
        files = payload.get("files")
        if files is not None and not isinstance(files, list):
            self._json({"error": "files must be a list"}, status=400)
            return

        prompt = build_agent_prompt(
            workspace,
            task,
            files=files,
            max_chars=int(payload.get("max_chars", 6000)),
        )
        result = ollama.chat(
            model,
            prompt["messages"],
            options={"num_predict": int(payload.get("num_predict", 1200))},
        )
        answer = result.get("message", {}).get("content", "")
        diff = extract_diff(answer)
        meta = {
            "workspace": prompt["workspace"],
            "mode": "propose",
            "has_diff": bool(diff),
        }
        run_id = store.add_run("agent_propose", task, "local", model, answer, meta)
        self._json(
            {
                "run_id": run_id,
                "model": model,
                "workspace": prompt["workspace"],
                "answer": answer,
                "diff": diff,
                "has_diff": bool(diff),
            }
        )

    def _agent_apply(self, payload: Dict[str, Any]) -> None:
        workspace = str(payload.get("workspace", ""))
        diff = str(payload.get("diff", ""))
        if not workspace:
            self._json({"error": "workspace is required"}, status=400)
            return
        if not diff.strip():
            self._json({"error": "diff is required"}, status=400)
            return

        result = apply_unified_diff(workspace, diff)
        run_id = store.add_run(
            "agent_apply",
            "apply unified diff",
            "local",
            "tool/git-apply",
            json.dumps(result, ensure_ascii=False),
            {"workspace": workspace, "applied": result["applied"]},
        )
        self._json({"run_id": run_id, **result}, status=200 if result["applied"] else 422)

    def _decision(self, payload: Dict[str, Any]):
        file_count = int(payload.get("file_count", 0))
        estimated_diff_lines = int(payload.get("estimated_diff_lines", 0))
        workspace = payload.get("workspace")
        if workspace:
            workspace_signals = route_signals_from_workspace(str(workspace))
            file_count = file_count or workspace_signals["file_count"]
            estimated_diff_lines = estimated_diff_lines or workspace_signals["estimated_diff_lines"]

        return decide_route(
            str(payload.get("input", "")),
            default_model=str(payload.get("model") or settings.default_model),
            weak_model=settings.weak_model,
            privacy=str(payload.get("privacy", "normal")),
            file_count=file_count,
            estimated_diff_lines=estimated_diff_lines,
        )

    def _path_and_query(self) -> Tuple[str, Dict[str, Any]]:
        parsed = urlparse(self.path)
        return parsed.path, parse_qs(parsed.query)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def _json(self, payload: Dict[str, Any], status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    server = ThreadingHTTPServer((settings.host, settings.port), LocalBrainHandler)
    print(f"LocalBrain server: http://{settings.host}:{settings.port}")
    print(f"Ollama: {settings.ollama_url}")
    server.serve_forever()


if __name__ == "__main__":
    main()
