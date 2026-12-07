"""Settings. Everything is a relative/pathlib path derived from the project folder, so it works from any drive on Windows."""
import os, pathlib
from dataclasses import dataclass, field

PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_CORS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"   # Vite and CRA dev servers

@dataclass(frozen=True)
class Settings:
    clean_csv: pathlib.Path = PROJECT_ROOT/"data/processed/materials_clean.csv"
    models_dir: pathlib.Path = PROJECT_ROOT/"models"
    reports_dir: pathlib.Path = PROJECT_ROOT/"reports"
    cors_origins: tuple = field(default_factory=lambda: tuple(o.strip() for o in os.environ.get("MMN_CORS_ORIGINS", DEFAULT_CORS).split(",") if o.strip()))
    log_level: str = field(default_factory=lambda: os.environ.get("MMN_LOG_LEVEL", "INFO").upper())
