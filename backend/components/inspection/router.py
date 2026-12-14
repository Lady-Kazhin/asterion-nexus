from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from components.inspection.service import InspectionService
from components.document.service import DocumentService
from components.access.service import AccessService
from components.integration.service import IntegrationService

router = APIRouter(prefix="/inspections", tags=["Inspection Management"])


# ---------- شکل داده‌هایی که از کلاینت میان (بدنه‌ی JSON) ----------
class DownloadRequest(BaseModel):
    engineerId: str


class StepRequest(BaseModel):
    stepId: str
    userId: str
    versionId: str
    observations: str
    completedAt: datetime
    downloadId: Optional[str] = None


class SubmissionRequest(BaseModel):
    submissionId: str
    userId: str
    downloadId: Optional[str] = None
    stepIds: List[str]


class SignRequest(BaseModel):
    signerId: str
    signatureReference: str


# ---------- اتصال سرویس‌ها به هم ----------
def make_service(db: Session) -> InspectionService:
    # همون مسیر خط‌چین‌های دیاگرام
    integration = IntegrationService(db)
    access = AccessService(db, integration)
    documents = DocumentService(db, access, integration)
    return InspectionService(db, documents, access, integration)


# ---------- آدرس‌های API ----------
@router.post("/{inspectionId}/download")
def download_inspection(inspectionId: str, req: DownloadRequest,
                        db: Session = Depends(get_db)):
    return make_service(db).downloadInspection(inspectionId, req.engineerId)


@router.post("/{inspectionId}/steps")
def record_step(inspectionId: str, req: StepRequest, db: Session = Depends(get_db)):
    return make_service(db).recordInspectionStep(
        inspectionId, req.stepId, req.userId, req.versionId,
        req.observations, req.completedAt, req.downloadId)


@router.post("/{inspectionId}/submissions")
def submit_inspection(inspectionId: str, req: SubmissionRequest,
                      db: Session = Depends(get_db)):
    return make_service(db).submitInspection(req.submissionId, inspectionId, req.userId,
                                             req.downloadId, req.stepIds)


@router.get("/{inspectionId}/reports")
def get_reports(inspectionId: str, userId: str, db: Session = Depends(get_db)):
    return make_service(db).getReports(inspectionId, userId)


@router.post("/reports/{reportVersionId}/sign")
def sign_report(reportVersionId: str, req: SignRequest, db: Session = Depends(get_db)):
    return make_service(db).signReport(reportVersionId, req.signerId, req.signatureReference)


@router.get("/{inspectionId}")
def get_inspection(inspectionId: str, userId: str, db: Session = Depends(get_db)):
    return make_service(db).getInspection(inspectionId, userId)



class ReviewRequest(BaseModel):
    reviewerId: str
    decision: str      # accept یا consolidate
    reason: str


@router.get("/{inspectionId}/sync-reviews")
def get_sync_reviews(inspectionId: str, userId: str, db: Session = Depends(get_db)):
    return make_service(db).getSyncReviews(inspectionId, userId)


@router.post("/sync-reviews/{reviewId}/decision")
def review_sync_conflict(reviewId: str, req: ReviewRequest, db: Session = Depends(get_db)):
    return make_service(db).reviewSyncConflict(reviewId, req.reviewerId,
                                               req.decision, req.reason)