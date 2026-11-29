from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8080
    database_path: str = "./data/times-over.db"
    static_dir: str | None = None
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    sse_heartbeat_seconds: float = 15.0
    host_stale_seconds: int = 90

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_static_dir(self) -> Path | None:
        if not self.static_dir:
            return None
        path = Path(self.static_dir)
        return path if path.is_dir() else None
