from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from components.inspection.service import InspectionService
from components.document.service import DocumentService
from components.access.service import AccessService
from components.integration.service import IntegrationService

router = APIRouter(prefix="/inspections", tags=["Inspection Management"])


class DownloadRequest(BaseModel):
    engineerId: str


class StepRequest(BaseModel):
    stepId: str
    userId: str
    versionId: str
    observations: str
    completedAt: datetime
    downloadId: Optional[str] = None


def make_service(db: Session) -> InspectionService:
    # سرویس‌ها رو به هم وصل می‌کنیم (همون مسیر خط‌چین‌های دیاگرام)
    integration = IntegrationService(db)
    access = AccessService(db, integration)
    documents = DocumentService(db, access, integration)
    return InspectionService(db, documents, access, integration)


@router.post("/{inspectionId}/download")
def download_inspection(inspectionId: str, req: DownloadRequest,
                        db: Session = Depends(get_db)):
    return make_service(db).downloadInspection(inspectionId, req.engineerId)


@router.post("/{inspectionId}/steps")
def record_step(inspectionId: str, req: StepRequest, db: Session = Depends(get_db)):
    return make_service(db).recordInspectionStep(
        inspectionId, req.stepId, req.userId, req.versionId,
        req.observations, req.completedAt, req.downloadId)


@router.get("/{inspectionId}")
def get_inspection(inspectionId: str, userId: str, db: Session = Depends(get_db)):
    return make_service(db).getInspection(inspectionId, userId)