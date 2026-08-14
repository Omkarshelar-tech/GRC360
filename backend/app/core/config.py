import os


class Settings:
    DATABASE_URL: str
    _raw_db_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://grc360_user:CHANGE_ME@localhost:5432/grc360"
    )
    if _raw_db_url.startswith("postgresql://"):
        DATABASE_URL = _raw_db_url.replace("postgresql://", "postgresql+psycopg://", 1)
    else:
        DATABASE_URL = _raw_db_url

    SECRET_KEY: str = os.getenv(
        "SECRET_KEY",
        "super_secret_signing_key_for_development_purposes_only_change_me_in_prod"
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    # CORS Origins parsed as comma-separated values
    CORS_ORIGINS_RAW: str = os.getenv("CORS_ORIGINS", "http://localhost:5173")

    @property
    def CORS_ORIGINS(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS_RAW.split(",") if origin.strip()]

    # Cookie security flag: default false for local dev HTTP, set true in prod envs
    SECURE_COOKIE: bool = os.getenv("SECURE_COOKIE", "false").lower() in ("true", "1")

settings = Settings()
