"""Подключение к базе. В документах (ПЗ5) PostgreSQL, для MVP взяли SQLite.
Переехать на Postgres: поменять DB_URL, остальной код не трогать."""
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DB_URL = os.getenv("DB_URL", "sqlite:///./starosta.db")
IS_SQLITE = DB_URL.startswith("sqlite")

engine = create_engine(
    DB_URL,
    # SQLite не любит, когда соединение переходит между потоками, а FastAPI так и делает
    connect_args={"check_same_thread": False} if IS_SQLITE else {},
)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _foreign_keys_on(dbapi_conn, _):
        # SQLite по умолчанию НЕ проверяет внешние ключи, а без них правило П5 не работает
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    # одна сессия на запрос: открыли, отдали, закрыли, даже если всё упало
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
