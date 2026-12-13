from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from components.access.service import AccessService
from components.integration.service import IntegrationService

router = APIRouter(prefix="/access", tags=["Access Control"])


@router.get("/check")
def check_access(userId: str, projectId: str, action: str = "read",
                 documentId: Optional[str] = None,
                 db: Session = Depends(get_db)):
    service = AccessService(db, IntegrationService(db))
    return service.checkAccess(userId, projectId, action, documentId)