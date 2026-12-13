from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from components.integration.service import IntegrationService

router = APIRouter(prefix="/integration", tags=["Integration"])


@router.get("/identity/{userId}")
def identity_status(userId: str, db: Session = Depends(get_db)):
    return IntegrationService(db).getIdentityStatus(userId)