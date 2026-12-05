"""Компонент «Отчёты» (ПЗ6). UC-4: сформировать и выгрузить отчёт.

В базу сам не ходит: отметки берёт у «Посещаемости» (ПЗ6, связь 6).
Готовый файл не хранит, собирает заново на каждый запрос (ПЗ7: «не хранится»)."""
from collections import defaultdict
from datetime import date, timedelta
from io import BytesIO
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Lesson, User
from .attendance import lessons_with_marks
from .users import group_students, own_group_id, require

router = APIRouter(prefix="/api/reports", tags=["Отчёты"])

SYMBOL = {"present": "+", "absent": "н", "excused": "у"}  # как в бумажном журнале, преподавателям привычно
FILL = {
    "absent": PatternFill("solid", fgColor="F8D7DA"),
    "excused": PatternFill("solid", fgColor="FFF3CD"),
}
HEAD = PatternFill("solid", fgColor="DCE6F1")


@router.get("/attendance.xlsx")
def attendance_report(
    date_from: date = Query(default_factory=lambda: date.today() - timedelta(days=30)),
    date_to: date = Query(default_factory=date.today),
    group_id: int | None = None,
    user: User = Depends(require("starosta", "teacher", "admin")),
    db: Session = Depends(get_db),
):
    # кто что видит: староста свою группу, преподаватель свои пары, учебный отдел всё
    scope: dict = {}
    if user.role == "starosta":
        scope["group_id"] = own_group_id(user)
    elif user.role == "teacher":
        scope["teacher_id"] = user.id
        if group_id:
            scope["group_id"] = group_id
    elif group_id:
        scope["group_id"] = group_id

    lessons = lessons_with_marks(db, date_from=date_from, date_to=date_to, **scope)

    by_group: dict[int, list[Lesson]] = defaultdict(list)
    for l in lessons:
        by_group[l.group_id].append(l)

    wb = Workbook()
    wb.remove(wb.active)
    if not by_group:
        ws = wb.create_sheet("Пусто")
        ws["A1"] = f"За период {date_from:%d.%m.%Y}–{date_to:%d.%m.%Y} отметок нет"
    for gid, group_lessons in by_group.items():
        _fill_sheet(wb, group_lessons, group_students(db, gid), date_from, date_to)

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    name = f"Посещаемость_{date_from:%d.%m}-{date_to:%d.%m.%Y}.xlsx"
    # filename* с quote: иначе кириллица в имени файла ломается в некоторых браузерах
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
    )


def _fill_sheet(wb: Workbook, lessons: list[Lesson], students: list[User], d1: date, d2: date):
    group = lessons[0].group
    ws = wb.create_sheet(group.name[:31])  # Excel не любит имена листов длиннее 31 символа
    ws["A1"] = f"Посещаемость группы {group.name} за {d1:%d.%m.%Y}–{d2:%d.%m.%Y}"
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = "+ был · н не был · у уважительная причина"
    ws["A2"].font = Font(italic=True, color="666666")

    # бывшие студенты группы, у которых остались отметки, тоже должны попасть в отчёт
    known = {s.id: s.full_name for s in students}
    for l in lessons:
        for m in l.marks:
            known.setdefault(m.student_id, m.student.full_name + " (не в группе)")
    rows = sorted(known.items(), key=lambda kv: kv[1])

    head_row = 4
    heads = ["№", "Студент"] + [f"{l.date:%d.%m}\n{l.pair_number} пара\n{l.discipline}" for l in lessons] \
        + ["Был", "Пропуски", "%"]
    for col, text in enumerate(heads, 1):
        c = ws.cell(head_row, col, text)
        c.font, c.fill = Font(bold=True), HEAD
        c.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    ws.row_dimensions[head_row].height = 60

    marks = {(l.id, m.student_id): m.status for l in lessons for m in l.marks}
    for i, (sid, name) in enumerate(rows, 1):
        r = head_row + i
        ws.cell(r, 1, i)
        ws.cell(r, 2, name)
        present = absent = 0
        for j, l in enumerate(lessons):
            status = marks.get((l.id, sid))
            c = ws.cell(r, 3 + j, SYMBOL.get(status, "—"))  # «—»: студента на момент пары не было в списке
            c.alignment = Alignment(horizontal="center")
            if status in FILL:
                c.fill = FILL[status]
            present += status == "present"
            absent += status == "absent"
        counted = sum((l.id, sid) in marks for l in lessons)
        base = 3 + len(lessons)
        ws.cell(r, base, present)
        ws.cell(r, base + 1, absent)
        ws.cell(r, base + 2, round(100 * present / counted) if counted else 0)

    ws.column_dimensions["A"].width = 5
    ws.column_dimensions["B"].width = 32
    for col in range(3, len(heads) + 1):
        ws.column_dimensions[get_column_letter(col)].width = 13
    ws.freeze_panes = ws.cell(head_row + 1, 3)  # шапка и ФИО не уезжают при прокрутке
