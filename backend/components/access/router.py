from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from components.access.service import AccessService
from components.integration.service import IntegrationService

router = APIRouter(prefix="/access", tags=["Access Control"])


def make_service(db: Session) -> AccessService:
    return AccessService(db, IntegrationService(db))


@router.get("/check")
def check_access(userId: str, projectId: str, action: str = "read",
                 documentId: Optional[str] = None,
                 db: Session = Depends(get_db)):
    return make_service(db).checkAccess(userId, projectId, action, documentId)


@router.get("/log")
def access_log(viewerId: str, limit: int = 20, db: Session = Depends(get_db)):
    return make_service(db).getRecentDecisions(viewerId, limit)