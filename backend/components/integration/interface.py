from abc import ABC, abstractmethod
from datetime import datetime


class IIntegrationService(ABC):
    """قرارداد کامپوننت Integration (IIntegrationService توی دیاگرام)"""

    @abstractmethod
    def getIdentityStatus(self, userId: str) -> dict:
        """وضعیت هویت کارمند: verified / conflict / unverified / unknown"""

    @abstractmethod
    def getCertifications(self, specialistId: str) -> list:
        """گواهی‌های متخصص (از سیستم HR)"""

    @abstractmethod
    def getQualificationsForUser(self, userId: str) -> list:
        """گواهی‌های یک کاربر (مثلاً مهندس بازرسی) از سیستم HR"""

    @abstractmethod
    def verifyClientApproval(self, specialistId: str, projectId: str,
                             start: datetime, end: datetime) -> dict:
        """آیا کلاینت این متخصص رو برای این پروژه و بازه تأیید کرده؟"""

        
    @abstractmethod
    def updateAssignmentStatus(self, authorisationId: str, status: str) -> dict:
        """شبیه‌سازی پیام سیستم پروژه: مأموریت تعلیق یا دوباره فعال می‌شه"""