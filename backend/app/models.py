"""Модель данных из ПЗ7 (бланки 2–4). Шесть сущностей, правила П1–П9.
Правила, которые может проверить сама база, записаны здесь ограничениями.
Остальные (П6, П7, П9) проверяют компоненты: база их сама не умеет."""
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

# Роли из ПЗ3. Отдельной таблицы нет: у роли нет своих сведений (ПЗ7, бланк 1)
ROLES = ("starosta", "student", "teacher", "admin")
# П3: других статусов не бывает
STATUSES = ("present", "absent", "excused")


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)  # «ЭФБО-17-25»
    institute: Mapped[str] = mapped_column(String(100), default="")
    course: Mapped[int] = mapped_column(Integer, default=1)

    members: Mapped[list["User"]] = relationship(back_populates="group")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in("role", ROLES), name="ck_user_role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150))
    login: Mapped[str] = mapped_column(String(50), unique=True)  # П1: логин не повторяется
    password_hash: Mapped[str] = mapped_column(String(200))  # пароль в открытом виде не храним никогда
    role: Mapped[str] = mapped_column(String(20))
    # 0..1: у преподавателя и учебного отдела группы нет (ПЗ7, связь 1)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id", ondelete="RESTRICT"))

    group: Mapped[Group | None] = relationship(back_populates="members")


class Lesson(Base):
    """Занятие: одна пара у группы в конкретный день.
    Создаётся при первой отметке (наш ответ на вопрос 1 из ПЗ7)."""
    __tablename__ = "lessons"
    __table_args__ = (
        # одна пара в один день у группы одна. Повторная отправка попадёт в то же занятие, дубля не будет
        UniqueConstraint("group_id", "date", "pair_number", name="uq_lesson_slot"),
        # индекс по группе и дате, как просили в ПЗ6 (бланк 4): чтобы отчёты не тормозили
        Index("ix_lesson_group_date", "group_id", "date"),
        CheckConstraint("pair_number BETWEEN 1 AND 8", name="ck_lesson_pair"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="RESTRICT"))
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    discipline: Mapped[str] = mapped_column(String(150))
    date: Mapped[date] = mapped_column(Date)
    pair_number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(30), default="лекция")  # лекция / практика / лаба

    group: Mapped[Group] = relationship()
    teacher: Mapped[User | None] = relationship()
    marks: Mapped[list["Mark"]] = relationship(back_populates="lesson", cascade="all, delete-orphan")


class Mark(Base):
    """Отметка: ассоциативная сущность «студент × занятие» со своим статусом (ПЗ7, сверка п.6)."""
    __tablename__ = "marks"
    __table_args__ = (
        UniqueConstraint("lesson_id", "student_id", name="uq_mark_once"),  # П2: одна отметка на пару
        CheckConstraint(_in("status", STATUSES), name="ck_mark_status"),  # П3
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # П5: у отметки обязательно есть занятие и студент
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str] = mapped_column(String(200), default="")  # причина отсутствия, если есть
    marked_at: Mapped[datetime] = mapped_column(DateTime)

    lesson: Mapped[Lesson] = relationship(back_populates="marks")
    student: Mapped[User] = relationship()


class Deadline(Base):
    __tablename__ = "deadlines"
    __table_args__ = (
        CheckConstraint("due_at >= created_at", name="ck_deadline_future"),  # П4, страховка на уровне базы
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))  # П5
    discipline: Mapped[str] = mapped_column(String(150))
    task: Mapped[str] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime)


class Question(Base):
    """Частый вопрос (QnA). Публикуется только вместе с ответом (ПЗ6, бланк 2)."""
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("groups.id", ondelete="CASCADE"))  # П5
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    published_at: Mapped[datetime] = mapped_column(DateTime)
