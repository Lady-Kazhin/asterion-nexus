from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from database import get_db
from components.document.service import DocumentService
from components.access.service import AccessService
from components.integration.service import IntegrationService

router = APIRouter(prefix="/documents", tags=["Document Management"])


# ---------- شکل داده‌هایی که از کلاینت میان (بدنه‌ی JSON) ----------
class SubmitVersionRequest(BaseModel):
    userId: str
    versionType: str = "original"
    sourceVersionId: Optional[str] = None
    region: Optional[str] = None
    language: Optional[str] = None


class ApproveRequest(BaseModel):
    reviewerId: str
    decision: str          # approved یا rejected


class PublishRequest(BaseModel):
    publisherId: str


class SiteApprovalRequest(BaseModel):
    authoriserId: str
    siteId: str
    validFrom: datetime
    validUntil: datetime


class SuspendRequest(BaseModel):
    authoriserId: str
    siteId: str


class ExceptionRequest(BaseModel):
    authoriserId: str
    siteId: str
    permittedWork: str
    reason: str
    authorityReference: str
    validFrom: datetime
    validUntil: datetime


class WithdrawRequest(BaseModel):
    requesterId: str


class ReuseRequest(BaseModel):
    userId: str
    targetProjectId: str
    section: Optional[str] = None


# ---------- اتصال سرویس‌ها به هم ----------
def make_service(db: Session) -> DocumentService:
    integration = IntegrationService(db)
    return DocumentService(db, AccessService(db, integration), integration)


# ---------- آدرس‌های API ----------
@router.post("/{documentId}/versions")
def submit_version(documentId: str, req: SubmitVersionRequest,
                   db: Session = Depends(get_db)):
    return make_service(db).submitDocumentVersion(
        documentId, req.userId, req.versionType, req.sourceVersionId,
        req.region, req.language)


@router.get("/{documentId}/versions")
def list_versions(documentId: str, userId: str, db: Session = Depends(get_db)):
    return make_service(db).getVersions(userId, documentId)


@router.post("/versions/{versionId}/approve")
def approve_version(versionId: str, req: ApproveRequest, db: Session = Depends(get_db)):
    return make_service(db).approveVersion(versionId, req.reviewerId, req.decision)


@router.post("/versions/{versionId}/publish")
def publish_version(versionId: str, req: PublishRequest, db: Session = Depends(get_db)):
    return make_service(db).publishVersion(versionId, req.publisherId)


@router.post("/versions/{versionId}/site-approval")
def approve_for_site(versionId: str, req: SiteApprovalRequest,
                     db: Session = Depends(get_db)):
    return make_service(db).approveForSite(versionId, req.siteId, req.authoriserId,
                                           req.validFrom, req.validUntil)


@router.post("/versions/{versionId}/site-suspension")
def suspend_for_site(versionId: str, req: SuspendRequest, db: Session = Depends(get_db)):
    return make_service(db).suspendForSite(versionId, req.siteId, req.authoriserId)


@router.post("/versions/{versionId}/exceptions")
def authorise_exception(versionId: str, req: ExceptionRequest,
                        db: Session = Depends(get_db)):
    return make_service(db).authoriseException(
        versionId, req.authoriserId, req.siteId, req.permittedWork, req.reason,
        req.authorityReference, req.validFrom, req.validUntil)


@router.post("/versions/{versionId}/reuse")
def record_reuse(versionId: str, req: ReuseRequest, db: Session = Depends(get_db)):
    return make_service(db).recordReuse(req.userId, req.targetProjectId,
                                        versionId, req.section)


@router.post("/contributions/{contributionId}/withdraw")
def withdraw_contribution(contributionId: int, req: WithdrawRequest,
                          db: Session = Depends(get_db)):
    return make_service(db).withdrawContribution(contributionId, req.requesterId)