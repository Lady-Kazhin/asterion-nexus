from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional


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