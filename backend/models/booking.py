from datetime import datetime, date
from typing import Optional
from sqlalchemy import String, DateTime, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base


class Specialist(Base):
    __tablename__ = "specialist"
    specialistId: Mapped[str] = mapped_column(String, primary_key=True)
    skills: Mapped[str] = mapped_column(String)   # مثلاً "welding,pressure-vessels"
    # هر متخصص یک حساب کاربری داره (unique یعنی دو متخصص یه حساب نمی‌گیرن)
    userId: Mapped[str] = mapped_column(
        ForeignKey("user_account.userId"), unique=True)

    certifications = relationship("Certification", back_populates="specialist")
    availabilities = relationship("Availability", back_populates="specialist")


class Certification(Base):
    __tablename__ = "certification"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    certificationType: Mapped[str] = mapped_column(String)
    validFrom: Mapped[date] = mapped_column(Date)
    expiryDate: Mapped[date] = mapped_column(Date)
    specialistId: Mapped[str] = mapped_column(ForeignKey("specialist.specialistId"))

    specialist = relationship("Specialist", back_populates="certifications")


class Availability(Base):
    __tablename__ = "availability"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    startTime: Mapped[datetime] = mapped_column(DateTime)
    endTime: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String)
    specialistId: Mapped[str] = mapped_column(ForeignKey("specialist.specialistId"))

    specialist = relationship("Specialist", back_populates="availabilities")


class ClientApproval(Base):
    __tablename__ = "client_approval"
    approvalId: Mapped[str] = mapped_column(String, primary_key=True)
    status: Mapped[str] = mapped_column(String)
    validFrom: Mapped[datetime] = mapped_column(DateTime)
    validUntil: Mapped[datetime] = mapped_column(DateTime)
    specialistId: Mapped[str] = mapped_column(ForeignKey("specialist.specialistId"))
    clientId: Mapped[str] = mapped_column(ForeignKey("client.clientId"))
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))


class Booking(Base):
    __tablename__ = "booking"
    bookingId: Mapped[str] = mapped_column(String, primary_key=True)
    startTime: Mapped[datetime] = mapped_column(DateTime)
    endTime: Mapped[datetime] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String, default="requested")
    specialistId: Mapped[str] = mapped_column(ForeignKey("specialist.specialistId"))
    projectId: Mapped[str] = mapped_column(ForeignKey("project.projectId"))
    requestedBy: Mapped[str] = mapped_column(ForeignKey("user_account.userId"))
    clientApprovalId: Mapped[Optional[str]] = mapped_column(
        ForeignKey("client_approval.approvalId"), nullable=True)