import os
from pathlib import Path

from dotenv import load_dotenv
import psycopg
from psycopg_pool import ConnectionPool
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data"
SCRIPTS_PATH = BASE_DIR / "scripts" / "schema.sql"

# Carrega o .env explicitamente a partir da raiz do projeto (BASE_DIR),
# independente de onde o script for executado.
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/imoveis"
)

pool = ConnectionPool(
    DATABASE_URL,
    min_size=1,
    max_size=5,
    timeout=15.0,
    kwargs={
        "row_factory": dict_row,
        "connect_timeout": 10,
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 3,
        "options": "-c statement_timeout=15000",
    },
    open=True,
)
