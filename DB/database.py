
import os
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager
from typing import Generator

DB_PATH = os.environ.get("DSS_DB_PATH", "portfolio_dss.db")
DATABASE_URL = os.environ.get("DSS_DATABASE_URL", f"sqlite:///{DB_PATH}")

IS_SQLITE = DATABASE_URL.startswith("sqlite")

engine_kwargs: dict = {"echo": False}
if IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


@contextmanager
def get_db() -> Generator[Session, None, None]:
    db: Session = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    from DB.db_models import (  # noqa: F401
        UserModel, PortfolioModel, AssetModel,
        PortfolioAssetModel, MarketDataModel,
        ForecastModelDB, ForecastResultModel,
        RiskMetricsModel, ReportModel,
    )
    Base.metadata.create_all(bind=engine)
    print(f"[DB] База даних ініціалізована: {DATABASE_URL}")


def drop_all() -> None:
    Base.metadata.drop_all(bind=engine)
