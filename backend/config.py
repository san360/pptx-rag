from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    log_level: str = "INFO"
    processor_url: str = "http://processor:8001"
    callback_base_url: str = "http://backend:8000"
    data_root: Path = Path(__file__).resolve().parents[1] / "data"
    azure_ai_foundry_resource_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_chat_deployment: str = ""
    azure_openai_embedding_deployment: str = ""
    azure_search_service_endpoint: str = ""
    azure_search_admin_key: str = ""
    azure_search_index_name: str = "pptx-slides"

    @property
    def ai_search_enabled(self) -> bool:
        return all(
            [
                self.azure_ai_foundry_resource_endpoint,
                self.azure_openai_embedding_deployment,
                self.azure_search_service_endpoint,
                self.azure_search_admin_key,
                self.azure_search_index_name,
            ]
        )

    @property
    def uploads_dir(self) -> Path:
        return self.data_root / "uploads"

    @property
    def processed_dir(self) -> Path:
        return self.data_root / "processed"


settings = Settings()
