from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional

class IInspectionService(ABC):
    """قرارداد کامپوننت Inspection Management (IInspectionService توی دیاگرام)"""

    @abstractmethod
    def downloadInspection(self, inspectionId: str, engineerId: str) -> dict:
        """دانلود بازرسی برای کار آفلاین، بعد از چک هویت، مأموریت، گواهی و روش"""

    @abstractmethod
    def recordInspectionStep(self, inspectionId: str, stepId: str, userId: str,
                             versionId: str, observations: str, completedAt: datetime,
                             downloadId: Optional[str] = None) -> dict:
        """ثبت یک مرحله همراه با شواهد (نسخه‌ی روش و مجوز)"""

    @abstractmethod
    def getInspection(self, inspectionId: str, userId: str) -> dict:
        """دیدن بازرسی و مرحله‌هاش (فقط برای کاربر مجاز)"""

        
    @abstractmethod
    def submitInspection(self, submissionId: str, inspectionId: str, userId: str,
                         downloadId: Optional[str], stepIds: List[str]) -> dict:
        """ارسال بازرسی بعد از اتصال، با بررسی تکرار و تغییرات"""

    @abstractmethod
    def signReport(self, reportVersionId: str, signerId: str,
                   signatureReference: str) -> dict:
        """امضای یک نسخه‌ی گزارش (بعد از امضا قفل می‌شه)"""

    @abstractmethod
    def getReports(self, inspectionId: str, userId: str) -> dict:
        """نسخه‌های گزارش یک بازرسی"""

        
    @abstractmethod
    def getSyncReviews(self, inspectionId: str, userId: str) -> dict:
        """لیست بازبینی‌های یک بازرسی"""

    @abstractmethod
    def reviewSyncConflict(self, reviewId: str, reviewerId: str,
                           decision: str, reason: str) -> dict:
        """تصمیم سرپرست درباره‌ی یک ارسال مشکل‌دار"""