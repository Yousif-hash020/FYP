"""University Database Manager.

Dedicated SQLite connection and session lifecycle manager for artifacts/university_students.db.
Completely isolated from NeuroProctor's operational database.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from neuroproctor.modules.university_data.models import UniversityBase

logger = logging.getLogger("neuroproctor.university_data")

ROOT_DIR = Path(__file__).resolve().parents[6]
DEFAULT_UNIVERSITY_DB_PATH = ROOT_DIR / "artifacts" / "university_students.db"


class UniversityDatabaseManager:
    """Singleton database manager for the separate University Student Database."""

    _instance: Optional[UniversityDatabaseManager] = None

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        if db_path is None:
            env_path = os.getenv("UNIVERSITY_SQLITE_PATH")
            self._db_path = Path(env_path) if env_path else DEFAULT_UNIVERSITY_DB_PATH
        else:
            self._db_path = Path(db_path)

        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._db_url = f"sqlite:///{self._db_path.as_posix()}"
        self._engine: Engine = create_engine(
            self._db_url,
            connect_args={"check_same_thread": False},
            echo=False,
        )
        self._session_factory = sessionmaker(
            bind=self._engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        self.init_db()

    @classmethod
    def get_instance(cls, db_path: Optional[Path | str] = None) -> UniversityDatabaseManager:
        if cls._instance is None:
            cls._instance = cls(db_path=db_path)
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        if cls._instance is not None:
            cls._instance._engine.dispose()
            cls._instance = None

    @property
    def engine(self) -> Engine:
        return self._engine

    @property
    def db_path(self) -> Path:
        return self._db_path

    def init_db(self) -> None:
        """Create all tables in the university student database."""
        UniversityBase.metadata.create_all(bind=self._engine)
        logger.info(f"Initialized University Database at {self._db_path}")

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        """Provide a transactional database session."""
        session: Session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def get_university_db() -> Generator[Session, None, None]:
    """FastAPI dependency for accessing the University Student Database."""
    manager = UniversityDatabaseManager.get_instance()
    with manager.session() as session:
        yield session
