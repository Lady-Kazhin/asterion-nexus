from datetime import datetime
from abc import ABC, abstractmethod
from typing import Optional


class IDocumentService(ABC):
    """قرارداد کامپوننت Document Management (IDocumentService توی دیاگرام)"""

    @abstractmethod
    def submitDocumentVersion(self, documentId: str, userId: str,
                              versionType: str = "original",
                              sourceVersionId: Optional[str] = None,
                              region: Optional[str] = None,
                              language: Optional[str] = None) -> dict:
        """ثبت نسخه‌ی جدید و فرستادن برای بازبینی"""

    @abstractmethod
    def approveVersion(self, versionId: str, reviewerId: str, decision: str) -> dict:
        """ثبت تأیید یا رد یک بازبین برای یک نسخه‌ی مشخص"""

    @abstractmethod
    def publishVersion(self, versionId: str, publisherId: str) -> dict:
        """انتشار نسخه‌ی تأییدشده"""

    @abstractmethod
    def getVersions(self, userId: str, documentId: str) -> dict:
        """لیست نسخه‌های یک سند (فقط برای کاربر مجاز)"""

    @abstractmethod
    def approveForSite(self, versionId: str, siteId: str, authoriserId: str,
                       validFrom: datetime, validUntil: datetime) -> dict:
        """تأیید یک نسخه‌ی منتشرشده برای یک سایت و بازه‌ی زمانی"""

    @abstractmethod
    def suspendForSite(self, versionId: str, siteId: str, authoriserId: str) -> dict:
        """تعلیق ایمنی یک نسخه برای یک سایت"""

    @abstractmethod
    def authoriseException(self, versionId: str, authoriserId: str, siteId: str,
                           permittedWork: str, reason: str, authorityReference: str,
                           validFrom: datetime, validUntil: datetime) -> dict:
        """ثبت استثنای موقت (هیچ‌وقت تعلیق ایمنی رو لغو نمی‌کنه)"""

        
    @abstractmethod
    def withdrawContribution(self, contributionId: int, requesterId: str) -> dict:
        """پس‌گرفتن مشارکت شریک (نمی‌ذاره استفاده‌ی جدید انجام بشه)"""

    @abstractmethod
    def recordReuse(self, userId: str, targetProjectId: str, versionId: str,
                    section: Optional[str] = None) -> dict:
        """ثبت اولین استفاده‌ی واقعی از یک نسخه توی یک پروژه"""

    
    @abstractmethod
    def checkProcedureForSite(self, versionId: str, siteId: str, at: datetime,
                              forEvidence: bool = False) -> dict:
        """آیا این نسخه برای این سایت و زمان، تأیید یا استثنای معتبر داره؟"""

    @abstractmethod
    def getGuidanceForSite(self, projectId: str, siteId: str, at: datetime) -> list:
        """نسخه‌های منتشرشده‌ی مجاز برای کار روی یک سایت (برای دانلود)"""