from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ebird_api_key: str = ""
    ors_api_key: str = ""
    inaturalist_user_agent: str = "wildlife-trail-explorer/0.1 (dev)"

    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
