"""Компонент «Дедлайны» (ПЗ6). UC-2: создать карточку, UC-5: посмотреть.
Правило П4: срок не в прошлом."""
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Deadline, User
from .users import own_group_id, require

router = APIRouter(prefix="/api/deadlines", tags=["Дедлайны"])

NEW_FOR = timedelta(days=2)  # столько дедлайн горит значком «новое»: это и есть «уведомление» (ПЗ7)


class DeadlineIn(BaseModel):
    # min_length=1 после strip проверяем руками: пробелы тоже не текст
    discipline: str = Field(max_length=150)
    task: str = Field(max_length=2000)
    due_at: datetime


class DeadlineOut(BaseModel):
    id: int
    discipline: str
    task: str
    due_at: datetime
    created_at: datetime
    is_new: bool
    is_overdue: bool


def _out(d: Deadline, now: datetime) -> DeadlineOut:
    return DeadlineOut(id=d.id, discipline=d.discipline, task=d.task, due_at=d.due_at,
                       created_at=d.created_at, is_new=now - d.created_at < NEW_FOR,
                       is_overdue=d.due_at < now)


@router.get("", response_model=list[DeadlineOut])
def list_deadlines(user: User = Depends(require("starosta", "student")), db: Session = Depends(get_db)):
    now = datetime.now()
    # просроченные за последнюю неделю тоже показываем: вдруг кто-то ещё не сдал
    rows = db.scalars(select(Deadline).where(
        Deadline.group_id == own_group_id(user), Deadline.due_at >= now - timedelta(days=7)
    ).order_by(Deadline.due_at))
    return [_out(d, now) for d in rows]


@router.post("", response_model=DeadlineOut, status_code=201)
def create_deadline(body: DeadlineIn, user: User = Depends(require("starosta")),
                    db: Session = Depends(get_db)):
    discipline, task = body.discipline.strip(), body.task.strip()
    if not discipline or not task:
        raise HTTPException(422, "Заполните предмет и суть задания")  # UC-2 шаг 4: проверка полноты
    now = datetime.now()
    due = body.due_at.replace(tzinfo=None)  # храним локальное время без зоны, сайт присылает так же
    if due <= now:
        raise HTTPException(422, "Срок сдачи уже прошёл, проверьте дату")  # UC-2, отклонение 2а / П4
    d = Deadline(group_id=own_group_id(user), discipline=discipline, task=task, due_at=due, created_at=now)
    db.add(d)
    db.commit()
    return _out(d, now)


@router.delete("/{deadline_id}", status_code=204)
def delete_deadline(deadline_id: int, user: User = Depends(require("starosta")),
                    db: Session = Depends(get_db)):
    d = db.get(Deadline, deadline_id)
    if not d or d.group_id != own_group_id(user):
        raise HTTPException(404, "Дедлайн не найден")
    db.delete(d)
    db.commit()
