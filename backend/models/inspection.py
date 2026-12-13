from datetime import datetime
from typing import Optional
from sqlalchemy import (String, DateTime, Boolean, ForeignKey, Table, Column)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base

# ---------- جدول‌های واسط (چند-به-چند) ----------
download_version = Table(
    "download_version", Base.metadata,
    Column("downloadId", ForeignKey("inspection_download.downloadId"), primary_key=True),
    Column("versionId", ForeignKey("document_version.versionId"), primary_key=True))

download_certification = Table(
    "download_certification", Base.metadata,
    Column("downloadId", ForeignKey("inspection_download.downloadId"), primary_key=True),
    Column("certificationId", ForeignKey("certification.id"), primary_key=True))

download_site_approval = Table(
    "download_site_approval", Base.metadata,
    Column("downloadId", ForeignKey("inspection_download.downloadId"), primary_key=True),
    Column("siteApprovalId", ForeignKey("site_approval.approvalId"), primary_key=True))

download_exception = Table(
    "download_exception", Base.metadata,
    Column("downloadId", ForeignKey("inspection_download.downloadId"), primary_key=True),
    Column("exceptionId", ForeignKey("temporary_exception.exceptionId"), primary_key=True))

step_certification = Table(
    "step_certification", Base.metadata,
    Column("stepId", ForeignKey("inspection_step.stepId"), primary_key=True),
    Column("certificationId", ForeignKey("certification.id"), primary_key=True))

sync_review_step = Table(
    "sync_review_step", Base.metadata,
    Column("reviewId", ForeignKey("sync_review.reviewId"), primary_key=True),
    Column("stepId", ForeignKey("inspection_step.stepId"), primary_key=True))

report_version_step = Table(
    "report_version_step", Base.metadata,
    Column("reportVersionId", ForeignKey("report_version.reportVersionId"), primary_key=True),
    Column("stepId", ForeignKey("inspection_step.stepId"), primary_key=True))


# ---------- کلاس‌ها ----------
class AssignmentAuthorisation(Base):
    __tablename__ = "assignment_authorisation"
    authorisationId: Mapped[str] = mapped_column(String, primary_key=True)
    siteId: Mapped[str] = mapped_column(String)
    permittedWork: Mapped[str] = mapped_column(String)
    validFrom: Mapped[datetime] = mapped_column(DateTime)
    validUntil: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="active")  # active/suspended
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))
    assignedEngineer: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))
    authorisedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))


class Inspection(Base):
    __tablename__ = "inspection"
    inspectionId: Mapped[str] = mapped_column(String, primary_key=True)
    siteId: Mapped[str] = mapped_column(String)
    inspectionTime: Mapped[datetime] = mapped_column(DateTime)
    syncStatus: Mapped[str] = mapped_column(String, default="synced")
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))


class InspectionDownload(Base):
    __tablename__ = "inspection_download"
    downloadId: Mapped[str] = mapped_column(String, primary_key=True)
    downloadedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    offlineValidUntil: Mapped[datetime] = mapped_column(DateTime)
    inspectionId: Mapped[str] = mapped_column(ForeignKey("inspection.inspectionId"))
    downloadedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))
    authorisationId: Mapped[str] = mapped_column(
        ForeignKey("assignment_authorisation.authorisationId"))


class InspectionStep(Base):
    __tablename__ = "inspection_step"
    stepId: Mapped[str] = mapped_column(String, primary_key=True)
    observations: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    completedAt: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, default="pending")
    inspectionId: Mapped[str] = mapped_column(ForeignKey("inspection.inspectionId"))
    # شواهد: دقیقاً کدوم نسخه و چه مجوزی موقع این مرحله بوده
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))
    authorisationId: Mapped[str] = mapped_column(
        ForeignKey("assignment_authorisation.authorisationId"))
    completedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))
    downloadId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("inspection_download.downloadId"), nullable=True)
    siteApprovalId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("site_approval.approvalId"), nullable=True)
    exceptionId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("temporary_exception.exceptionId"), nullable=True)


class ReportVersion(Base):
    __tablename__ = "report_version"
    reportVersionId: Mapped[str] = mapped_column(String, primary_key=True)
    createdAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    inspectionId: Mapped[str] = mapped_column(ForeignKey("inspection.inspectionId"))
    # نسخه‌ی تجمیعی به نسخه‌ی قبلی لینک می‌شه و جایگزینش نمی‌شه
    derivedFromId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("report_version.reportVersionId"), nullable=True)

    derivedFrom = relationship("ReportVersion",
                               remote_side="ReportVersion.reportVersionId")


class SignedReport(Base):
    __tablename__ = "signed_report"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    signedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    signatureReference: Mapped[str] = mapped_column(String)
    immutable: Mapped[bool] = mapped_column(Boolean, default=True)
    reportVersionId: Mapped[str] = mapped_column(
        ForeignKey("report_version.reportVersionId"))
    signedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))


class InspectionSubmission(Base):
    __tablename__ = "inspection_submission"
    # کلاینت خودش این آی‌دی رو می‌سازه؛ ارسال مجدد همون آی‌دی = بدون رکورد تکراری
    submissionId: Mapped[str] = mapped_column(String, primary_key=True)
    receivedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    status: Mapped[str] = mapped_column(String, default="received")
    inspectionId: Mapped[str] = mapped_column(ForeignKey("inspection.inspectionId"))
    reportVersionId: Mapped[str] = mapped_column(
        ForeignKey("report_version.reportVersionId"))


class SyncReview(Base):
    __tablename__ = "sync_review"
    reviewId: Mapped[str] = mapped_column(String, primary_key=True)
    checkedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    guidanceChanged: Mapped[bool] = mapped_column(Boolean, default=False)
    assignmentChanged: Mapped[bool] = mapped_column(Boolean, default=False)
    decision: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    inspectionId: Mapped[str] = mapped_column(ForeignKey("inspection.inspectionId"))
    submissionId: Mapped[str] = mapped_column(
        ForeignKey("inspection_submission.submissionId"))
    reviewedBy: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_account.userId"), nullable=True)