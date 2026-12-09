import os
from pathlib import Path
from pydantic_settings import BaseSettings


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    APP_NAME: str = "Vocational College Automated Timetabling System"
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(BASE_DIR / 'vocational_timetable.db').as_posix()}",
    )
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "*")
    FONTS_DIR: Path = BASE_DIR / "fonts"
    DEFAULT_MAX_TEACHER_HOURS: int = 20

    class Config:
        env_file = ".env"


settings = Settings()
