import os
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker


class DatabaseManager:
    def __init__(self, database_url: str | None = None):
        self.database_url = database_url or os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg://postgres:postgres@localhost:5432/employee_helpdesk",
        )
        self.engine = create_engine(self.database_url, pool_pre_ping=True)
        self.session_factory = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.Base = declarative_base()

    def get_session(self):
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def create_tables(self):
        self.Base.metadata.create_all(bind=self.engine)


_database = DatabaseManager()
engine = _database.engine
SessionLocal = _database.session_factory
Base = _database.Base

def get_db():
    yield from _database.get_session()
