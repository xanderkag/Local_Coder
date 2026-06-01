import json
from typing import Any, Dict, List
from urllib import error, request


class OllamaClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def health(self) -> bool:
        try:
            self.models()
            return True
        except OSError:
            return False

    def models(self) -> List[str]:
        payload = self._get("/api/tags")
        return [item["name"] for item in payload.get("models", [])]

    def chat(self, model: str, messages: List[Dict[str, str]], stream: bool = False, options: Dict[str, Any] = None) -> Dict[str, Any]:
        payload = {
            "model": model,
            "messages": messages,
            "stream": stream,
        }
        if options:
            payload["options"] = options
        return self._post(
            "/api/chat",
            payload,
            timeout=600,
        )

    def _get(self, path: str, timeout: int = 10) -> Dict[str, Any]:
        try:
            with request.urlopen(f"{self.base_url}{path}", timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Ollama HTTP {exc.code}: {body}") from exc

    def _post(self, path: str, payload: Dict[str, Any], timeout: int = 60) -> Dict[str, Any]:
        data = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Ollama HTTP {exc.code}: {body}") from exc
