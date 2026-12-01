from pathlib import Path
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str 
    TOKEN_EXPIRE_HOURS: int
    INTEGRATION_API_KEY: SecretStr | None = None
    DEMO_LIBRARIAN_PASSWORD: SecretStr | None = None
    DEMO_READER_PASSWORD: SecretStr | None = None
    model_config = SettingsConfigDict(
        env_ignore_empty=True,
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
