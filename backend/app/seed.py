"""Демо-данные, чтобы было что показать на защите. Заливаются только в пустую базу."""
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .components.users import hash_password
from .models import Deadline, Group, Lesson, Mark, Question, User

STUDENTS = [
    "Алексеев Артём", "Белова Дарья", "Васильев Илья", "Григорьева Анна", "Егоров Максим",
    "Жукова Полина", "Зайцев Кирилл", "Ильина Софья", "Козлов Тимур", "Лебедева Мария",
]


def seed_if_empty(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)):
        return  # база уже живая, ничего не трогаем

    g = Group(name="ЭФБО-17-25", institute="Институт перспективных технологий", course=2)
    db.add(g)
    db.flush()  # нужен g.id прямо сейчас

    def user(name, login, role, group=None):
        u = User(full_name=name, login=login, password_hash=hash_password(login), role=role,
                 group_id=group.id if group else None)
        db.add(u)
        return u

    # пароль у демо-пользователей совпадает с логином. В бою так, конечно, нельзя
    user("Учебный отдел", "admin", "admin")
    teacher = user("Смирнова Ольга Петровна", "teacher", "teacher")
    user("Орлов Сергей Викторович", "teacher2", "teacher")
    user("Морозов Никита", "starosta", "starosta", g)
    studs = [user(n, f"student{i}" if i else "student", "student", g) for i, n in enumerate(STUDENTS)]
    db.flush()

    # пара прошлых занятий, чтобы отчёт сразу был не пустым
    for days_ago, pair, disc in ((2, 1, "Архитектура ИС"), (1, 2, "Базы данных")):
        lesson = Lesson(group_id=g.id, teacher_id=teacher.id, discipline=disc, kind="лекция",
                        date=date.today() - timedelta(days=days_ago), pair_number=pair)
        db.add(lesson)
        for i, s in enumerate(studs + [db.scalar(select(User).where(User.login == "starosta"))]):
            status = "absent" if (i + days_ago) % 5 == 0 else "excused" if i == 7 else "present"
            lesson.marks.append(Mark(student_id=s.id, status=status, marked_at=datetime.now(),
                                     reason="Справка" if status == "excused" else ""))

    now = datetime.now()
    db.add_all([
        Deadline(group_id=g.id, discipline="Архитектура ИС", task="Сдать ПЗ №8: обоснование технологий",
                 due_at=(now + timedelta(days=3)).replace(hour=23, minute=59, second=0, microsecond=0),
                 created_at=now),
        Deadline(group_id=g.id, discipline="Базы данных", task="Лабораторная №4: нормализация",
                 due_at=(now + timedelta(days=9)).replace(hour=18, minute=0, second=0, microsecond=0),
                 created_at=now - timedelta(days=5)),
        Question(group_id=g.id, question="Где брать задания к практикам?",
                 answer="В СДО, раздел курса «Архитектура ИС». Ссылка закреплена в чате группы.",
                 published_at=now - timedelta(days=4)),
        Question(group_id=g.id, question="Что делать, если пропустил пару по болезни?",
                 answer="Принести справку старосте в течение 3 дней: отметка станет «уважительная причина».",
                 published_at=now - timedelta(days=1)),
    ])
    db.commit()
