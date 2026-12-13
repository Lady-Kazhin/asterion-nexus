from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from components.integration.service import IntegrationService

router = APIRouter(prefix="/integration", tags=["Integration"])


class AssignmentStatusRequest(BaseModel):
    status: str   # active یا suspended


@router.get("/identity/{userId}")
def identity_status(userId: str, db: Session = Depends(get_db)):
    return IntegrationService(db).getIdentityStatus(userId)


# شبیه‌سازی پیامی که از سیستم پروژه می‌رسه
@router.post("/assignments/{authorisationId}/status")
def assignment_status(authorisationId: str, req: AssignmentStatusRequest,
                      db: Session = Depends(get_db)):
    return IntegrationService(db).updateAssignmentStatus(authorisationId, req.status)