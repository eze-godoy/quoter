from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_secret: str = "change-me"
    database_url: str = "sqlite+aiosqlite:///./data/app.db"
    admin_email: str = "admin@example.com"
    google_books_api_key: str = ""


settings = Settings()
