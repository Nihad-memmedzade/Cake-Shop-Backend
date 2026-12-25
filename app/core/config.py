import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]


def load_env_file() -> None:
    env_path = BASE_DIR / ".env"

    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()

        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file()

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()

DATABASE_URL = os.getenv("DATABASE_URL") or "postgresql+psycopg2:///cake_house"
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]


if APP_ENV in {"production", "prod"}:
    if not os.getenv("DATABASE_URL"):
        raise RuntimeError("DATABASE_URL must be configured in production")
    if (
        not os.getenv("SECRET_KEY")
        or len(SECRET_KEY.strip()) < 32
        or SECRET_KEY.startswith("change-this")
    ):
        raise RuntimeError("A unique SECRET_KEY must be configured in production")
