from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.citation import Feedback
from app.models.conversation import Conversation, Message
from app.models.user import User
from app.schemas import FeedbackIn

router = APIRouter(prefix="/api", tags=["feedback"])


@router.post("/feedback", status_code=201)
def feedback(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    msg = db.scalar(
        select(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Message.id == body.message_id, Conversation.user_id == user.id, Message.role == "assistant")
    )
    if msg is None:
        raise HTTPException(404, "Message not found")
    db.add(Feedback(message_id=msg.id, user_id=user.id, rating=body.rating, comment=body.comment))
    db.commit()
    return {"ok": True}
