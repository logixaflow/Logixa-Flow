from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DEFAULT_SQLITE = f"sqlite:///{Path(__file__).resolve().parents[1] / 'logixa_flow.db'}"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_SQLITE)

if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
    engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
else:
    connect_args = {"connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "10"))}
    # Supabase transaction-mode poolers do not support session-bound prepared
    # statements. Psycopg 3 auto-prepares repeated queries by default, which can
    # fail during startup seeding with DuplicatePreparedStatement (_pg3_N).
    # Disable auto-prepare only for the psycopg 3 dialect; psycopg2 does not
    # accept this connection argument.
    database_driver = make_url(DATABASE_URL).drivername
    # Some hosting providers supply `postgresql://` / `postgres://` URLs while
    # SQLAlchemy resolves them to Psycopg 3 in this environment.
    if database_driver in {"postgres", "postgresql", "postgresql+psycopg"}:
        connect_args["prepare_threshold"] = None
    engine = create_engine(
        DATABASE_URL,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=int(os.getenv("DB_POOL_RECYCLE_SECONDS", "300")),
        pool_size=int(os.getenv("DB_POOL_SIZE", "5")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "10")),
        pool_timeout=int(os.getenv("DB_POOL_TIMEOUT", "15")),
    )

if DATABASE_URL.startswith("postgresql") or DATABASE_URL.startswith("postgres://"):
    try:
        from sqlalchemy import event

        @event.listens_for(engine, "connect")
        def _register_pgvector(dbapi_connection, _connection_record) -> None:
            try:
                module_name = type(dbapi_connection).__module__
                if module_name.startswith("psycopg2"):
                    from pgvector.psycopg2 import register_vector
                else:
                    from pgvector.psycopg import register_vector
                register_vector(dbapi_connection)
            except Exception:
                pass
            try:
                timeout_ms = max(1000, int(os.getenv("DB_STATEMENT_TIMEOUT_MS", "15000")))
                cur = dbapi_connection.cursor()
                cur.execute(f"SET statement_timeout = {timeout_ms}")
                cur.close()
            except Exception:
                pass
    except Exception:
        pass

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
