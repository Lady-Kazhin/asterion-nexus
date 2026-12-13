from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class DocumentVersion(Base):
    __tablename__ = "document_version"
    versionId: Mapped[str] = mapped_column(String, primary_key=True)
    versionNumber: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String, default="draft")
    region: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    language: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    # original / regional / translation
    versionType: Mapped[str] = mapped_column(String, default="original")
    createdAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    documentId: Mapped[str] = mapped_column(ForeignKey("document.documentId"))
    createdBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))
    # رابطه‌ی «derived from»: نسخه‌ی منطقه‌ای/ترجمه به نسخه‌ی مبدا وصله
    derivedFromId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("document_version.versionId"), nullable=True)

    derivedFrom = relationship("DocumentVersion",
                               remote_side="DocumentVersion.versionId")


class Approval(Base):
    __tablename__ = "approval"
    approvalId: Mapped[str] = mapped_column(String, primary_key=True)
    decision: Mapped[str] = mapped_column(String)          # approved / rejected
    decisionDate: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))
    approvedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))


class SiteApproval(Base):
    __tablename__ = "site_approval"
    approvalId: Mapped[str] = mapped_column(String, primary_key=True)
    siteId: Mapped[str] = mapped_column(String)
    validFrom: Mapped[datetime] = mapped_column(DateTime)
    validUntil: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="active")
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))
    authorisedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))


class TemporaryException(Base):
    __tablename__ = "temporary_exception"
    exceptionId: Mapped[str] = mapped_column(String, primary_key=True)
    siteId: Mapped[str] = mapped_column(String)
    permittedWork: Mapped[str] = mapped_column(String)
    reason: Mapped[str] = mapped_column(String)
    authorityReference: Mapped[str] = mapped_column(String)
    authorisedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    validFrom: Mapped[datetime] = mapped_column(DateTime)
    validUntil: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="active")
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))
    authorisedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))


class PartnerContribution(Base):
    __tablename__ = "partner_contribution"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    partnerId: Mapped[str] = mapped_column(String)
    sectionReference: Mapped[str] = mapped_column(String)
    # خالی = هنوز پس گرفته نشده. پر شد = شریک کنارش گذاشته
    withdrawnAt: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))


class ReusePermission(Base):
    __tablename__ = "reuse_permission"
    permissionId: Mapped[str] = mapped_column(String, primary_key=True)
    approvedScope: Mapped[str] = mapped_column(String)     # کل سند یا فقط بخشی
    grantedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    validUntil: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="active")
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))
    grantedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))


class DocumentReuse(Base):
    __tablename__ = "document_reuse"
    # قانون: هر پروژه برای هر نسخه فقط یک بار شمرده بشه
    __table_args__ = (UniqueConstraint("projectId", "versionId",
                                       name="one_reuse_per_project_version"),)
    reuseId: Mapped[str] = mapped_column(String, primary_key=True)
    firstUsedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))
    versionId: Mapped[str] = mapped_column(ForeignKey("document_version.versionId"))
    permissionId: Mapped[str] = mapped_column(
        ForeignKey("reuse_permission.permissionId"))