from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class UserAccount(Base):
    __tablename__ = "user_account"
    userId: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[str] = mapped_column(String)
    # نقش کاربر: Employee, Engineer, ProjectManager, ...
    role: Mapped[str] = mapped_column(String)


class IdentityConflict(Base):
    __tablename__ = "identity_conflict"
    conflictId: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str] = mapped_column(String, default="open")
    resolution: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    resolvedAt: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # چه کسی حل کرده (رابطه‌ی «resolved by»)
    resolvedBy: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_account.userId"), nullable=True)

    staffIdentities = relationship("StaffIdentity", back_populates="conflict")


class StaffIdentity(Base):
    __tablename__ = "staff_identity"
    # شماره‌ی staffId ممکنه بین سیستم‌ها تکراری باشه،
    # برای همین یه کلید داخلی جدا داریم
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    staffId: Mapped[str] = mapped_column(String)
    sourceSystem: Mapped[str] = mapped_column(String)
    verificationStatus: Mapped[str] = mapped_column(String, default="unverified")
    # حساب تأییدشده (۰ یا ۱ تا): تا تأیید نشده خالیه
    verifiedUserId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("user_account.userId"), nullable=True)
    # اگه تعارض داشته باشه، به رکورد تعارض وصله
    conflictId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("identity_conflict.conflictId"), nullable=True)

    conflict = relationship("IdentityConflict", back_populates="staffIdentities")


class AccessPermission(Base):
    __tablename__ = "access_permission"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    accessType: Mapped[str] = mapped_column(String)   # مثلاً read, write
    expiryDate: Mapped[datetime] = mapped_column(DateTime)
    userId: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))
    # اگه خالی باشه یعنی دسترسی به کل پروژه، نه یه سند خاص
    documentId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("document.documentId"), nullable=True)
    
    

class AccessDecision(Base):
    __tablename__ = "access_decision"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    decidedAt: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    userId: Mapped[str] = mapped_column(String)
    projectId: Mapped[str] = mapped_column(String)
    action: Mapped[str] = mapped_column(String)
    documentId: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    decision: Mapped[str] = mapped_column(String)     # granted / denied / pending
    reason: Mapped[str] = mapped_column(String)