"""Chat orchestration: conversation persistence, RAG call, citation logging (spec sections 11, 15)."""
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import log_event
from app.models.citation import Citation
from app.models.conversation import Conversation, Message
from app.models.user import User
from app.services.rag_service import AnswerResult, get_rag_service

log = logging.getLogger(__name__)


class ChatService:
    def ask(
        self,
        db: Session,
        user: User,
        message: str,
        conversation_id: int | None = None,
        mode_hint: str | None = None,
        language: str | None = None,
    ) -> dict:
        conv = self._get_or_create(db, user, conversation_id, message)
        history = [{"role": m.role, "content": m.content} for m in conv.messages[-6:]]

        user_msg = Message(conversation_id=conv.id, role="user", content=message)
        db.add(user_msg)
        db.flush()

        result: AnswerResult = get_rag_service().answer(db, message, mode_hint=mode_hint, language=language, history=history)

        meta = {
            "sections": result.sections,
            "sources": result.sources,
            "validation": result.validation,
            "domain": result.domain,
            "high_risk": result.high_risk,
            "insufficient": result.insufficient,
            "clarification_needed": result.clarification_needed,
            "retried": result.retried,
            "fallback_used": result.fallback_used,
            "top_score": result.top_score,
            "retrieved_chunk_ids": [c.chunk_id for c in result.retrieved],
            "source_provision_ids": [s["provision_id"] for s in result.sources],
            "llm": f"{settings.llm_provider}:{settings.llm_model}",
        }
        if result.extra.get("sides"):
            meta["sides"] = result.extra["sides"]
        bot_msg = Message(
            conversation_id=conv.id,
            role="assistant",
            content=result.answer,
            language=result.language,
            mode=result.mode,
            low_confidence=result.low_confidence,
            meta=meta,
        )
        db.add(bot_msg)
        db.flush()
        for s in result.sources:
            db.add(Citation(message_id=bot_msg.id, provision_id=s["provision_id"], relevance_score=s["relevance"], label=s["reference"]))
        db.commit()

        log_event(
            log,
            "chat_answer",
            user_id=user.id,
            conversation_id=conv.id,
            message_id=bot_msg.id,
            mode=result.mode,
            language=result.language,
            source_provision_ids=meta["source_provision_ids"],
            validation_passed=result.validation.get("passed"),
            low_confidence=result.low_confidence,
        )
        return {
            "conversation_id": conv.id,
            "message_id": bot_msg.id,
            "answer": result.answer,
            "sections": result.sections,
            "sources": result.sources,
            "mode": result.mode,
            "language": result.language,
            "domain": result.domain,
            "high_risk": result.high_risk,
            "low_confidence": result.low_confidence,
            "insufficient_evidence": result.insufficient,
            "clarification_needed": result.clarification_needed,
            "validation": result.validation,
            "sides": result.extra.get("sides"),
        }

    @staticmethod
    def _get_or_create(db: Session, user: User, conversation_id: int | None, first_message: str) -> Conversation:
        if conversation_id:
            conv = db.scalar(select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user.id))
            if conv is None:
                raise LookupError("Conversation not found")
            return conv
        conv = Conversation(user_id=user.id, title=first_message.strip()[:60] or "New conversation")
        db.add(conv)
        db.flush()
        return conv


_chat = ChatService()


def get_chat_service() -> ChatService:
    return _chat
