"""Проверяем правила из ПЗ7 и права из НФТ 3. Запуск: python -m pytest -q"""
import os
import tempfile
from datetime import date, datetime, timedelta

# своя временная база, чтобы тесты не трогали рабочую
os.environ["DB_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:  # with: запускает lifespan, а значит создание таблиц и демо-данные
        yield c


def login(client, who):
    r = client.post("/api/auth/login", json={"login": who, "password": who})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def students(client, h):
    return client.get("/api/my-group/students", headers=h).json()


def test_wrong_password(client):
    assert client.post("/api/auth/login", json={"login": "admin", "password": "nope"}).status_code == 401


def test_no_token(client):
    assert client.get("/api/deadlines").status_code == 401


def test_student_cannot_mark(client):
    # НФТ 3: редактировать могут только староста и админ
    h = login(client, "student")
    r = client.post("/api/attendance", headers=h, json={
        "discipline": "X", "date": str(date.today()), "pair_number": 1,
        "marks": [{"student_id": 1, "status": "present"}]})
    assert r.status_code == 403


def test_mark_whole_group_and_resend(client):
    h = login(client, "starosta")
    group = students(client, h)
    body = {"discipline": "Матан", "date": str(date.today()), "pair_number": 3,
            "marks": [{"student_id": s["id"], "status": "present"} for s in group]}
    r = client.post("/api/attendance", headers=h, json=body)
    assert r.status_code == 200, r.text
    lesson_id = r.json()["id"]

    # повторная отправка черновика: то же занятие, без дублей (П2)
    body["marks"][0]["status"] = "absent"
    r2 = client.post("/api/attendance", headers=h, json=body)
    assert r2.json()["id"] == lesson_id
    assert r2.json()["total"] == len(group)
    assert r2.json()["present"] == len(group) - 1


def test_duplicate_student_in_one_request(client):
    h = login(client, "starosta")
    sid = students(client, h)[0]["id"]
    r = client.post("/api/attendance", headers=h, json={
        "discipline": "X", "date": str(date.today()), "pair_number": 4,
        "marks": [{"student_id": sid, "status": "present"}, {"student_id": sid, "status": "absent"}]})
    assert r.status_code == 422  # П2


def test_bad_status(client):
    h = login(client, "starosta")
    sid = students(client, h)[0]["id"]
    r = client.post("/api/attendance", headers=h, json={
        "discipline": "X", "date": str(date.today()), "pair_number": 5,
        "marks": [{"student_id": sid, "status": "сбежал"}]})
    assert r.status_code == 422  # П3


def test_stranger_and_atomic(client):
    # П6 + П8: один чужой студент, и не сохраняется вообще ничего
    h = login(client, "starosta")
    ha = login(client, "admin")
    g2 = client.post("/api/admin/groups", headers=ha, json={"name": "ТЕСТ-01-25"}).json()
    stranger = client.post("/api/admin/users", headers=ha, json={
        "full_name": "Чужой Студент", "login": "stranger", "password": "1234",
        "role": "student", "group_id": g2["id"]}).json()
    own = students(client, h)[0]["id"]
    r = client.post("/api/attendance", headers=h, json={
        "discipline": "X", "date": str(date.today()), "pair_number": 6,
        "marks": [{"student_id": own, "status": "present"}, {"student_id": stranger["id"], "status": "present"}]})
    assert r.status_code == 422
    lessons = client.get("/api/attendance/lessons", headers=h).json()
    assert not any(l["pair_number"] == 6 and l["date"] == str(date.today()) for l in lessons)


def test_edit_window(client):
    h = login(client, "starosta")
    sid = students(client, h)[0]["id"]
    old = date.today() - timedelta(days=30)
    r = client.post("/api/attendance", headers=h, json={
        "discipline": "X", "date": str(old), "pair_number": 1, "marks": [{"student_id": sid, "status": "present"}]})
    assert r.status_code == 409  # П9


def test_deadline_in_past(client):
    h = login(client, "starosta")
    past = (datetime.now() - timedelta(hours=1)).isoformat(timespec="minutes")
    r = client.post("/api/deadlines", headers=h, json={"discipline": "БД", "task": "Лаба", "due_at": past})
    assert r.status_code == 422  # П4, UC-2 отклонение 2а


def test_deadline_ok_and_student_sees(client):
    h = login(client, "starosta")
    due = (datetime.now() + timedelta(days=1)).isoformat(timespec="minutes")
    r = client.post("/api/deadlines", headers=h, json={"discipline": "ОС", "task": "Реферат", "due_at": due})
    assert r.status_code == 201
    seen = client.get("/api/deadlines", headers=login(client, "student")).json()
    assert any(d["task"] == "Реферат" and d["is_new"] for d in seen)  # UC-5


def test_qna_needs_answer(client):
    h = login(client, "starosta")
    assert client.post("/api/qna", headers=h, json={"question": "Когда сессия?", "answer": "  "}).status_code == 422


def test_unique_login(client):
    ha = login(client, "admin")
    r = client.post("/api/admin/users", headers=ha, json={
        "full_name": "Двойник", "login": "student", "password": "1234", "role": "teacher"})
    assert r.status_code == 409  # П1


def test_one_starosta_per_group(client):
    ha = login(client, "admin")
    users = client.get("/api/admin/users", headers=ha).json()
    student = next(u for u in users if u["login"] == "student1")
    r = client.patch(f"/api/admin/users/{student['id']}", headers=ha, json={"role": "starosta"})
    assert r.status_code == 409  # П7


def test_teacher_report(client):
    h = login(client, "teacher")
    assert len(client.get("/api/attendance/lessons", headers=h).json()) >= 2  # демо-пары
    r = client.get("/api/reports/attendance.xlsx", headers=h)
    assert r.status_code == 200
    assert r.content[:2] == b"PK"  # xlsx это zip-архив
