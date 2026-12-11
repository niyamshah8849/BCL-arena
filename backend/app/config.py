from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "BCL ARENA"
    database_url: str = "postgresql+psycopg://bcl:bclpass@localhost:5432/bcl_arena"
    secret_key: str = "change-this-to-a-long-random-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 720
    # Comma-separated origins. Example:
    # http://localhost:8000,http://127.0.0.1:8000,https://your-app.vercel.app
    cors_origins: str = "http://localhost:8000,http://127.0.0.1:8000"
    # Optional regex for preview domains (e.g. https://.*\.vercel\.app)
    cors_origin_regex: str = ""

    admin_email: str = ""
    admin_password: str = ""
    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "bcl-images"

    admin_name: str = "BCL Admin"

    @property
    def cors_origins_list(self) -> List[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.cors_origins.replace("\n", ",").split(",") if o.strip()]


settings = Settings()
