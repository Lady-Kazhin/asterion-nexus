from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from components.booking.service import BookingService
from components.access.service import AccessService
from components.integration.service import IntegrationService

router = APIRouter(prefix="/booking", tags=["Specialist Booking"])


class BookingRequest(BaseModel):
    userId: str
    specialistId: str
    projectId: str
    startTime: datetime
    endTime: datetime
    requiredSkills: str = ""


def make_service(db: Session) -> BookingService:
    # سرویس‌ها رو به هم وصل می‌کنیم (همون مسیر خط‌چین‌های دیاگرام)
    integration = IntegrationService(db)
    return BookingService(db, AccessService(db, integration), integration)


@router.get("/specialists")
def find_specialists(userId: str, projectId: str, startTime: datetime,
                     endTime: datetime, requiredSkills: str = "",
                     db: Session = Depends(get_db)):
    return make_service(db).findSpecialists(userId, projectId, requiredSkills,
                                            startTime, endTime)


@router.post("/book")
def book_specialist(req: BookingRequest, db: Session = Depends(get_db)):
    return make_service(db).bookSpecialist(req.userId, req.specialistId, req.projectId,
                                           req.startTime, req.endTime, req.requiredSkills)