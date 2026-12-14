from abc import ABC, abstractmethod
from typing import Optional


class IAccessService(ABC):
    """قرارداد کامپوننت Access Control (IAccessService توی دیاگرام)"""

    @abstractmethod
    def checkAccess(self, userId: str, projectId: str, action: str,
                    documentId: Optional[str] = None) -> dict:
        """نتیجه: granted / denied / pending همراه با دلیل (و ثبت تصمیم)"""

    @abstractmethod
    def getRecentDecisions(self, viewerId: str, limit: int = 20) -> dict:
        """آخرین تصمیم‌های دسترسی (فقط برای سرپرست)"""