from pydantic_settings import BaseSettings
from pathlib import Path

BASE_DIR = Path(__file__).parent


class Settings(BaseSettings):
    secret_key: str = "change-me-in-production"
    database_url: str = f"sqlite:///{BASE_DIR}/isniff.db"
    debug: bool = False

    # Wigle credentials (set in .env)
    wigle_api_key: str = ""

    # Google Maps API key for map tiles
    google_maps_api_key: str = ""

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
