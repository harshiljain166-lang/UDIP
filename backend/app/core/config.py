from pathlib import Path
from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "UDIP"
    APP_ENV: str = "development"
    DEBUG: bool = False

    DATABASE_URL: str
    UDIP_JWT_SECRET: str = ""
    UDIP_SETUP_SECRET: str = ""

    STORAGE_MODE: str = "local"
    LOCAL_STORAGE_PATH: str = "storage/uploads"
    UDIP_STORAGE_ROOT: str = ""

    CORS_ORIGINS: list[str] = []

    MAX_UPLOAD_SIZE_BYTES: int = 2 * 1024 * 1024 * 1024
    UPLOAD_CHUNK_SIZE_BYTES: int = 1024 * 1024

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_environment_security(self):
        environment = self.APP_ENV.strip().lower()

        if environment not in {"development", "testing", "production"}:
            raise ValueError(
                "APP_ENV must be development, testing, or production."
            )

        if environment == "production":
            if self.DEBUG:
                raise ValueError("DEBUG must be False in production.")

            if len(self.UDIP_JWT_SECRET) < 32:
                raise ValueError(
                    "Production requires a JWT secret of at least 32 characters."
                )

            if len(self.UDIP_SETUP_SECRET) < 32:
                raise ValueError(
                    "Production requires a setup secret of at least 32 characters."
                )

            if not self.CORS_ORIGINS:
                raise ValueError(
                    "Production requires at least one CORS_ORIGINS entry."
                )

            for origin in self.CORS_ORIGINS:
                parsed = urlsplit(origin)

                if (
                    origin == "*"
                    or parsed.scheme != "https"
                    or not parsed.netloc
                    or parsed.path
                    or parsed.query
                    or parsed.fragment
                ):
                    raise ValueError(
                        "Production CORS origins must be exact HTTPS origins."
                    )

        return self


settings = Settings()
