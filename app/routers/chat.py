import json
import logging
from collections.abc import AsyncIterator

import anyio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import iterate_in_threadpool, run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.dependencies import get_current_user
from app.models import Chat, Message, User
from app.schemas import ChatOut, MessageOut, Question
from app.services.llm import LLMError, stream_answer
from app.services.search import list_sources, remove_sources, search_knowledge

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chats", tags=["chat"])

HISTORY_LIMIT = 10


def get_own_chat(db: Session, chat_id: int, user: User) -> Chat:
    chat = db.get(Chat, chat_id)
    if chat is None or chat.user_id != user.id:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat


def remove_from_message(db: Session, chat: Chat, message_id: int, title: str) -> None:
    """Editing a question removes it and everything after it."""
    message = db.get(Message, message_id)
    if message is None or message.chat_id != chat.id or message.role != "user":
        raise HTTPException(status_code=404, detail="Message not found")
    db.execute(
        delete(Message).where(Message.chat_id == chat.id, Message.id >= message_id)
    )
    if db.scalar(select(Message.id).where(Message.chat_id == chat.id).limit(1)) is None:
        chat.title = title


def load_history(db: Session, chat: Chat) -> list[tuple[str, str]]:
    recent = db.scalars(
        select(Message)
        .where(Message.chat_id == chat.id, Message.content != "")
        .order_by(Message.id.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    return [(m.role, remove_sources(m.content)) for m in reversed(recent)]


def save_answer(answer_id: int, content: str) -> None:
    with SessionLocal() as db:
        db.execute(
            update(Message).where(Message.id == answer_id).values(content=content)
        )
        db.commit()


def line(**data) -> str:
    return json.dumps(data) + "\n"


async def answer_lines(
    chat_id: int,
    question_id: int,
    answer_id: int,
    history: list[tuple[str, str]],
    question: str,
) -> AsyncIterator[str]:
    """Sends one JSON object per line: start, then text pieces, maybe an error."""
    parts: list[str] = []
    try:
        yield line(type="start", chat_id=chat_id, message_id=question_id)
        earlier = [content for role, content in history if role == "user"]
        previous = earlier[-1] if earlier else ""
        results = await run_in_threadpool(search_knowledge, question, previous)
        sections = [section for section, score in results]

        answer = stream_answer(history, question, sections)
        async for text in iterate_in_threadpool(answer):
            if text:
                parts.append(text)
                yield line(type="text", text=text)

        sources = list_sources("".join(parts), sections)
        if sources:
            parts.append(sources)
            yield line(type="text", text=sources)
    except LLMError:
        yield line(type="error", detail="GAMEX could not finish the answer.")
    except Exception:
        logger.exception("Could not answer the question")
        yield line(type="error", detail="Something went wrong. Please try again.")
    finally:
        # Also runs when the user presses Stop, so the partial answer is kept.
        # shield=True lets the save finish even though the request was cancelled.
        with anyio.CancelScope(shield=True):
            if parts:
                await run_in_threadpool(save_answer, answer_id, "".join(parts))


@router.post("/ask")
def ask(
    data: Question,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    title = data.message[:60]
    if data.chat_id is None:
        chat = Chat(user_id=user.id, title=title)
        db.add(chat)
        db.flush()
    else:
        chat = get_own_chat(db, data.chat_id, user)
        if data.edit_message_id is not None:
            remove_from_message(db, chat, data.edit_message_id, title)
    history = load_history(db, chat)

    question = Message(chat_id=chat.id, role="user", content=data.message)
    db.add(question)
    db.flush()
    # Saved empty first, so messages stay in order; filled in when it finishes
    answer = Message(chat_id=chat.id, role="assistant", content="")
    db.add(answer)
    db.flush()
    lines = answer_lines(chat.id, question.id, answer.id, history, data.message)
    db.commit()
    return StreamingResponse(lines, media_type="application/x-ndjson")


@router.get("", response_model=list[ChatOut])
def list_chats(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return db.scalars(
        select(Chat).where(Chat.user_id == user.id).order_by(Chat.id.desc())
    ).all()


@router.get("/{chat_id}/messages", response_model=list[MessageOut])
def list_messages(
    chat_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    chat = get_own_chat(db, chat_id, user)
    return db.scalars(
        select(Message)
        .where(Message.chat_id == chat.id, Message.content != "")
        .order_by(Message.id)
    ).all()
