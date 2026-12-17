import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(
    dotenv_path=PROJECT_ROOT / ".env"
)


def get_database_url() -> URL:
    return URL.create(
        drivername="postgresql+psycopg",
        username=os.environ["RELAY_POSTGRES_USER"],
        password=os.environ["RELAY_POSTGRES_PASSWORD"],
        host=os.getenv(
            "RELAY_POSTGRES_HOST",
            "127.0.0.1",
        ),
        port=int(
            os.getenv(
                "RELAY_POSTGRES_PORT",
                "5438",
            )
        ),
        database=os.environ["RELAY_POSTGRES_DB"],
    )
