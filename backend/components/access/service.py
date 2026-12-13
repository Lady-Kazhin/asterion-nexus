from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from components.access.interface import IAccessService
from components.integration.interface import IIntegrationService
from models import UserAccount, AccessPermission


class AccessService(IAccessService):

    # فلش خط‌چین دیاگرام: Access Control از IIntegrationService استفاده می‌کنه
    def __init__(self, db: Session, integration: IIntegrationService):
        self.db = db
        self.integration = integration

    def checkAccess(self, userId: str, projectId: str, action: str,
                    documentId: Optional[str] = None) -> dict:

        # ۱) کاربر وجود داره؟
        if not self.db.get(UserAccount, userId):
            return self._result("denied", "User does not exist")

        # ۲) هویت تأییدشده است؟ (قانون staffId تکراری)
        identity = self.integration.getIdentityStatus(userId)
        if identity["status"] == "conflict":
            return self._result("denied", identity["reason"])
        if identity["status"] != "verified":
            return self._result("pending", identity["reason"])

        # ۳) مجوز معتبر برای این پروژه و این کار داره؟
        query = (self.db.query(AccessPermission)
                 .filter(AccessPermission.userId == userId,
                         AccessPermission.projectId == projectId,
                         AccessPermission.accessType == action,
                         AccessPermission.expiryDate > datetime.now()))
        permission = query.all()
        allowed = [p for p in permission
                   if p.documentId is None or p.documentId == documentId]
        if not allowed:
            return self._result("denied", "No valid permission for this project and action")

        return self._result("granted", "Access granted")

    def _result(self, decision: str, reason: str) -> dict:
        return {"decision": decision, "reason": reason}