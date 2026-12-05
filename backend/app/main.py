"""Серверное приложение «Староста Хелпер» (контейнер из ПЗ5).
Запуск: uvicorn app.main:app --reload   ·   Документация API: http://localhost:8000/docs"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .components import attendance, deadlines, qna, reports, users
from .db import Base, SessionLocal, engine
from .seed import seed_if_empty


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Для MVP таблицы создаём сами. Когда схема начнёт меняться, подключим Alembic
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_if_empty(db)
    yield


app = FastAPI(title="Староста Хелпер", version="0.1.0-mvp", lifespan=lifespan)

# Порядок совпадает с диаграммой компонентов ПЗ6
for component in (users, attendance, deadlines, qna, reports):
    app.include_router(component.router)


@app.get("/api/health")
def health():
    return {"ok": True}


# Если сайт собран (npm run build), отдаём его отсюда же: один процесс, один порт
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        file = DIST / path
        # любой неизвестный путь отдаём index.html, дальше разберётся сам React
        return FileResponse(file if path and file.is_file() else DIST / "index.html")
