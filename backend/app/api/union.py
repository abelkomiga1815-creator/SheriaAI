from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.models.user import User
from app.services.union_service import UnionService

router = APIRouter(prefix="/api/union", tags=["union"])


@router.get("/topics")
def union_topics(user: User = Depends(get_current_user)):
    return UnionService().topics()
