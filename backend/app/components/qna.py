"""Компонент «QnA» (ПЗ6). UC-3: опубликовать ответ на частый вопрос, UC-5: прочитать."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Question, User
from .users import own_group_id, require

router = APIRouter(prefix="/api/qna", tags=["QnA"])


class QuestionIn(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(max_length=5000)


class QuestionOut(BaseModel):
    id: int
    question: str
    answer: str
    published_at: datetime


@router.get("", response_model=list[QuestionOut])
def list_questions(user: User = Depends(require("starosta", "student")), db: Session = Depends(get_db)):
    return db.scalars(select(Question).where(Question.group_id == own_group_id(user))
                      .order_by(Question.published_at.desc())).all()


@router.post("", response_model=QuestionOut, status_code=201)
def create_question(body: QuestionIn, user: User = Depends(require("starosta")),
                    db: Session = Depends(get_db)):
    q, a = body.question.strip(), body.answer.strip()
    if not q or not a:
        # вопрос без ответа не публикуем: студенту нужен ответ, а не ещё один вопрос (ПЗ6)
        raise HTTPException(422, "Нужны и вопрос, и ответ")
    item = Question(group_id=own_group_id(user), question=q, answer=a, published_at=datetime.now())
    db.add(item)
    db.commit()
    return item


@router.delete("/{question_id}", status_code=204)
def delete_question(question_id: int, user: User = Depends(require("starosta")),
                    db: Session = Depends(get_db)):
    item = db.get(Question, question_id)
    if not item or item.group_id != own_group_id(user):
        raise HTTPException(404, "Вопрос не найден")
    db.delete(item)
    db.commit()
