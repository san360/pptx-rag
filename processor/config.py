from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    processor_host: str = "0.0.0.0"
    processor_port: int = 8001
    work_root: Path = Path(__file__).resolve().parents[1] / "data"
    log_level: str = "INFO"
    azure_ai_foundry_resource_endpoint: str = ""
    azure_openai_chat_deployment: str = ""
    azure_openai_api_key: str = ""

    @property
    def uploads_dir(self) -> Path:
        return self.work_root / "uploads"

    @property
    def processed_dir(self) -> Path:
        return self.work_root / "processed"

    @property
    def assets_dir(self) -> Path:
        return self.processed_dir / "assets"


settings = Settings()
