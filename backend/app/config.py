from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./infernexus.db"
    infernexus_secret_key: str = "development-only-change-me"
    access_token_minutes: int = 720
    backend_cors_origins: str = "http://localhost:3000"
    ollama_base_url: str = "http://localhost:11434"


settings = Settings()
