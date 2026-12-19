"""Компонент «Посещаемость» (ПЗ6). UC-1: отметить посещаемость.

Хозяин сущностей «Занятие» и «Отметка». Правила: П2, П3, П6, П8, П9.
«Отчёты» берут отметки отсюда, через lessons_with_marks(), а не из базы напрямую."""
import os
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import Lesson, Mark, User
from .users import group_students, own_group_id, require

router = APIRouter(prefix="/api/attendance", tags=["Посещаемость"])

# П9: сколько дней можно исправлять отметку. Точное число ещё не назвал заказчик (вопрос 3 ПЗ7)
EDIT_WINDOW_DAYS = int(os.getenv("EDIT_WINDOW_DAYS", "3"))


class MarkIn(BaseModel):
    student_id: int
    status: Literal["present", "absent", "excused"]  # П3: опечатку в статусе отобьёт сама схема
    reason: str = Field(default="", max_length=200)


class AttendanceIn(BaseModel):
    discipline: str = Field(min_length=1, max_length=150)
    date: date
    pair_number: int = Field(ge=1, le=8)
    kind: str = "лекция"
    teacher_id: int | None = None
    marks: list[MarkIn] = Field(min_length=1)


class MarkOut(BaseModel):
    student_id: int
    student_name: str
    status: str
    reason: str


class LessonOut(BaseModel):
    id: int
    group_id: int
    group_name: str
    discipline: str
    date: date
    pair_number: int
    kind: str
    teacher_id: int | None
    teacher_name: str | None
    present: int
    total: int
    marks: list[MarkOut] = []

    @classmethod
    def of(cls, l: Lesson, with_marks: bool = False) -> "LessonOut":
        return cls(
            id=l.id, group_id=l.group_id, group_name=l.group.name, discipline=l.discipline,
            date=l.date, pair_number=l.pair_number, kind=l.kind, teacher_id=l.teacher_id,
            teacher_name=l.teacher.full_name if l.teacher else None,
            present=sum(m.status == "present" for m in l.marks), total=len(l.marks),
            marks=[MarkOut(student_id=m.student_id, student_name=m.student.full_name,
                           status=m.status, reason=m.reason)
                   for m in sorted(l.marks, key=lambda m: m.student.full_name)] if with_marks else [],
        )


# ---------- сервис: эту функцию зовут «Отчёты» ----------

def lessons_with_marks(db: Session, *, date_from: date, date_to: date,
                       group_id: int | None = None, teacher_id: int | None = None) -> list[Lesson]:
    q = (select(Lesson)
         .where(Lesson.date.between(date_from, date_to))
         # selectinload: тянем отметки одним запросом, а не по запросу на каждую пару
         .options(selectinload(Lesson.marks).selectinload(Mark.student),
                  selectinload(Lesson.group), selectinload(Lesson.teacher))
         .order_by(Lesson.date, Lesson.pair_number))
    if group_id is not None:
        q = q.where(Lesson.group_id == group_id)
    if teacher_id is not None:
        q = q.where(Lesson.teacher_id == teacher_id)
    return list(db.scalars(q))


def _scope(user: User) -> dict:
    """Кто какие занятия видит (правила доступа под ER-диаграммой ПЗ7)."""
    if user.role == "starosta":
        return {"group_id": own_group_id(user)}
    if user.role == "teacher":
        return {"teacher_id": user.id}  # преподаватель видит только свои пары
    return {}  # учебный отдел видит всё


# ---------- UC-1 ----------

@router.post("", response_model=LessonOut)
def save_attendance(body: AttendanceIn, user: User = Depends(require("starosta")),
                    db: Session = Depends(get_db)):
    group_id = own_group_id(user)
    today = date.today()

    if body.date > today:
        raise HTTPException(422, "Нельзя отметить пару, которой ещё не было")
    if body.date < today - timedelta(days=EDIT_WINDOW_DAYS):
        # П9: старые отметки трогать нельзя, иначе журнал теряет доверие
        raise HTTPException(409, f"Отмечать и исправлять можно только {EDIT_WINDOW_DAYS} дн. после пары")

    if body.teacher_id is not None:
        t = db.get(User, body.teacher_id)
        if not t or t.role != "teacher":
            raise HTTPException(422, "Выбранный преподаватель не найден")

    ids = [m.student_id for m in body.marks]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "Один студент отмечен дважды")  # П2 ещё до базы

    allowed = {s.id for s in group_students(db, group_id)}
    if stranger := set(ids) - allowed:
        # П6: чужих студентов в журнал своей группы не пускаем
        raise HTTPException(422, f"Не из вашей группы: id {sorted(stranger)}")

    # Ищем занятие в этом слоте. Нашли: это повторная отправка (например, черновик после обрыва сети).
    # Тогда обновляем отметки, а не плодим дубли. Так повторная отправка безопасна
    lesson = db.scalar(select(Lesson).where(
        Lesson.group_id == group_id, Lesson.date == body.date, Lesson.pair_number == body.pair_number))
    if lesson is None:
        lesson = Lesson(group_id=group_id, date=body.date, pair_number=body.pair_number,
                        discipline="", kind="")
        db.add(lesson)
    lesson.discipline, lesson.kind, lesson.teacher_id = body.discipline.strip(), body.kind, body.teacher_id

    now = datetime.now()
    existing = {m.student_id: m for m in lesson.marks}
    for m in body.marks:
        mark = existing.get(m.student_id)
        if mark is None:
            lesson.marks.append(Mark(student_id=m.student_id, status=m.status,
                                     reason=m.reason.strip(), marked_at=now))
        elif (mark.status, mark.reason) != (m.status, m.reason.strip()):
            mark.status, mark.reason, mark.marked_at = m.status, m.reason.strip(), now

    # П8: один commit, значит сохранятся все отметки или ни одной
    db.commit()
    db.refresh(lesson)
    return LessonOut.of(lesson, with_marks=True)


@router.get("/lessons", response_model=list[LessonOut])
def list_lessons(date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
                 date_to: date = Query(default_factory=date.today),
                 user: User = Depends(require("starosta", "teacher", "admin")),
                 db: Session = Depends(get_db)):
    lessons = lessons_with_marks(db, date_from=date_from, date_to=date_to, **_scope(user))
    return [LessonOut.of(l) for l in reversed(lessons)]  # свежие сверху


@router.get("/lessons/{lesson_id}", response_model=LessonOut)
def get_lesson(lesson_id: int, user: User = Depends(require("starosta", "teacher", "admin")),
               db: Session = Depends(get_db)):
    lesson = db.get(Lesson, lesson_id)
    scope = _scope(user)
    # чужое занятие отвечаем как «не найдено»: так не видно, что оно вообще существует
    if (not lesson
            or ("group_id" in scope and lesson.group_id != scope["group_id"])
            or ("teacher_id" in scope and lesson.teacher_id != scope["teacher_id"])):
        raise HTTPException(404, "Занятие не найдено")
    return LessonOut.of(lesson, with_marks=True)
