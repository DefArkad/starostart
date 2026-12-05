"""Компонент «Пользователи и права» (ПЗ6).

Вахтёр системы: вход, роли, группы. Права проверяются ТОЛЬКО здесь
(ПЗ6, бланк 4: одно правило в одном месте, а не в пяти).
Остальные компоненты подключают current_user / require(...) и получают
запрос уже проверенным."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ROLES, Group, User

router = APIRouter(prefix="/api", tags=["Пользователи и права"])

# В бою SECRET_KEY задаётся через переменную окружения, иначе после перезапуска все вылетят из системы
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
TOKEN_TTL = 60 * 60 * 12  # 12 часов: хватит на весь учебный день


# ---------- пароли и токены (только стандартная библиотека, без лишних зависимостей) ----------

def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)  # у каждого своя соль: одинаковые пароли дадут разные хэши
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$", 1)
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(check, digest)  # сравнение за постоянное время, по нему не подобрать пароль


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def make_token(user_id: int) -> str:
    # мини-JWT: полезная нагрузка + подпись. Подделать без SECRET_KEY не выйдет
    payload = _b64(json.dumps({"uid": user_id, "exp": int(time.time()) + TOKEN_TTL}).encode())
    sig = _b64(hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def read_token(token: str) -> int | None:
    try:
        payload, sig = token.split(".")
        good = _b64(hmac.new(SECRET_KEY.encode(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return data["uid"] if data["exp"] > time.time() else None
    except (ValueError, KeyError, json.JSONDecodeError):
        return None


# ---------- зависимости: через них идёт каждый запрос ----------

def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    uid = read_token(authorization.removeprefix("Bearer ").strip())
    user = db.get(User, uid) if uid else None
    if not user:
        raise HTTPException(401, "Нужно войти заново")
    return user


def require(*roles: str):
    """Пропускает дальше только нужные роли. Пример: Depends(require("starosta"))."""
    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            # сайт и так прячет лишние кнопки, но верить ему нельзя (ПЗ5, НФТ 3)
            raise HTTPException(403, "Для вашей роли это недоступно")
        return user
    return checker


def own_group_id(user: User) -> int:
    """Группа старосты или студента. Без группы отмечать и публиковать нечего."""
    if user.group_id is None:
        raise HTTPException(400, "Вы не привязаны к группе, обратитесь в учебный отдел")
    return user.group_id


def group_students(db: Session, group_id: int) -> list[User]:
    # староста тоже студент своей группы, его тоже отмечают
    return list(db.scalars(
        select(User).where(User.group_id == group_id, User.role.in_(("student", "starosta")))
        .order_by(User.full_name)
    ))


# ---------- схемы ----------

class LoginIn(BaseModel):
    login: str
    password: str


class UserOut(BaseModel):
    id: int
    full_name: str
    login: str
    role: str
    group_id: int | None
    group_name: str | None = None

    @classmethod
    def of(cls, u: User) -> "UserOut":
        return cls(id=u.id, full_name=u.full_name, login=u.login, role=u.role,
                   group_id=u.group_id, group_name=u.group.name if u.group else None)


class GroupIn(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    institute: str = ""
    course: int = Field(default=1, ge=1, le=6)


class GroupOut(GroupIn):
    id: int


class UserIn(BaseModel):
    full_name: str = Field(min_length=2)
    login: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=4)
    role: str
    group_id: int | None = None


class UserPatch(BaseModel):
    role: str | None = None
    group_id: int | None = None
    clear_group: bool = False  # отдельный флаг, чтобы отличать «убрать группу» от «не менять»


# ---------- вход ----------

@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.login == body.login.strip()))
    if not user or not verify_password(body.password, user.password_hash):
        # не говорим, что именно не так: логин или пароль. Меньше подсказок взломщику
        raise HTTPException(401, "Неверный логин или пароль")
    return {"token": make_token(user.id), "user": UserOut.of(user)}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return UserOut.of(user)


@router.get("/my-group/students", response_model=list[UserOut])
def my_group_students(user: User = Depends(require("starosta")), db: Session = Depends(get_db)):
    # UC-1 шаг 2: система отдаёт актуальный список группы
    return [UserOut.of(u) for u in group_students(db, own_group_id(user))]


@router.get("/teachers", response_model=list[UserOut])
def teachers(_: User = Depends(require("starosta", "admin")), db: Session = Depends(get_db)):
    return [UserOut.of(u) for u in db.scalars(select(User).where(User.role == "teacher").order_by(User.full_name))]


# ---------- UC-6: учебный отдел управляет группами и правами ----------

def _check_one_starosta(db: Session, role: str | None, group_id: int | None, except_id: int | None = None):
    """П7: в группе не больше одного старосты."""
    if role != "starosta" or group_id is None:
        return
    taken = db.scalar(select(User).where(
        User.role == "starosta", User.group_id == group_id, User.id != (except_id or 0)))
    if taken:
        raise HTTPException(409, f"В группе уже есть староста: {taken.full_name}")


def _check_role(role: str | None, group_id: int | None):
    if role is None:
        return
    if role not in ROLES:
        raise HTTPException(422, f"Роль должна быть одной из: {', '.join(ROLES)}")
    if role in ("starosta", "student") and group_id is None:
        raise HTTPException(422, "Студенту и старосте нужна группа")


@router.get("/admin/groups", response_model=list[GroupOut])
def list_groups(_: User = Depends(require("admin")), db: Session = Depends(get_db)):
    return db.scalars(select(Group).order_by(Group.name)).all()


@router.post("/admin/groups", response_model=GroupOut, status_code=201)
def create_group(body: GroupIn, _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    group = Group(**body.model_dump())
    db.add(group)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Группа с таким названием уже есть")
    return group


@router.get("/admin/users", response_model=list[UserOut])
def list_users(_: User = Depends(require("admin")), db: Session = Depends(get_db)):
    return [UserOut.of(u) for u in db.scalars(select(User).order_by(User.role, User.full_name))]


@router.post("/admin/users", response_model=UserOut, status_code=201)
def create_user(body: UserIn, _: User = Depends(require("admin")), db: Session = Depends(get_db)):
    _check_role(body.role, body.group_id)
    _check_one_starosta(db, body.role, body.group_id)
    user = User(full_name=body.full_name.strip(), login=body.login.strip(),
                password_hash=hash_password(body.password), role=body.role, group_id=body.group_id)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # П1 сработал на уровне базы
        raise HTTPException(409, "Такой логин уже занят")
    return UserOut.of(user)


@router.patch("/admin/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserPatch, _: User = Depends(require("admin")),
                db: Session = Depends(get_db)):
    user = db.get(User, user_id) or _not_found()
    role = body.role or user.role
    group_id = None if body.clear_group else (body.group_id if body.group_id is not None else user.group_id)
    _check_role(role, group_id)
    _check_one_starosta(db, role, group_id, except_id=user.id)
    # Вопрос 5 из ПЗ7 (перевод студента) открыт: старые отметки остаются за прежними занятиями
    user.role, user.group_id = role, group_id
    db.commit()
    return UserOut.of(user)


def _not_found():
    raise HTTPException(404, "Не найдено")
