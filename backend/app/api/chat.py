import logging
import traceback
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_chat
from app.core.database import get_db
from app.core.logging import log_event
from app.models.conversation import Conversation
from app.models.user import User
from app.schemas import ChatIn, ChatOut, ConversationDetailOut, ConversationOut
from app.services.chat_service import get_chat_service
from app.services.llm_service import LLMError

router = APIRouter(prefix="/api", tags=["chat"])

log = logging.getLogger("sheria")


def _server_error(exc: Exception) -> HTTPException:
    log_event(
        log,
        "chat_unhandled_error",
        error=repr(exc),
        trace=traceback.format_exc(limit=10),
    )
    return HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "An unexpected error occurred")


@router.post("/chat", response_model=ChatOut)
def chat(body: ChatIn, user: User = Depends(rate_limit_chat), db: Session = Depends(get_db)):
    try:
        return get_chat_service().ask(db, user, body.message, body.conversation_id, body.mode_hint, body.language)
    except LookupError:
        raise HTTPException(404, "Conversation not found")
    except LLMError as exc:
        log_event(log, "chat_llm_unavailable", user_id=user.id, error=str(exc))
        raise HTTPException(503, "Answer service is temporarily unavailable")
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise _server_error(exc) from exc


@router.get("/conversations", response_model=list[ConversationOut])
def conversations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.scalars(
        select(Conversation).where(Conversation.user_id == user.id).order_by(Conversation.updated_at.desc()).limit(100)
    ).all()


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def conversation_detail(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    return conv


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    db.delete(conv)
    db.commit()
