from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    host: str = os.getenv("LOCALBRAIN_HOST", "127.0.0.1")
    port: int = int(os.getenv("LOCALBRAIN_PORT", "8787"))
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    default_model: str = os.getenv("LOCALBRAIN_MODEL", "qwen2.5-coder:14b")
    weak_model: str = os.getenv("LOCALBRAIN_WEAK_MODEL", "qwen2.5-coder:7b")
    db_path: str = os.getenv("LOCALBRAIN_DB", "localbrain.sqlite3")


settings = Settings()

