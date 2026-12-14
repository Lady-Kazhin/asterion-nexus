from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from components.access.interface import IAccessService
from components.integration.interface import IIntegrationService
from models import UserAccount, AccessPermission, AccessDecision


class AccessService(IAccessService):

    # فلش خط‌چین دیاگرام: Access Control از IIntegrationService استفاده می‌کنه
    def __init__(self, db: Session, integration: IIntegrationService):
        self.db = db
        self.integration = integration

    def checkAccess(self, userId: str, projectId: str, action: str,
                    documentId: Optional[str] = None) -> dict:
        result = self._decide(userId, projectId, action, documentId)

        # هر تصمیم ثبت می‌شه (چه کسی، چه کاری، نتیجه، دلیل)
        self.db.add(AccessDecision(userId=userId, projectId=projectId, action=action,
                                   documentId=documentId, decision=result["decision"],
                                   reason=result["reason"]))
        self.db.commit()
        return result

    def _decide(self, userId, projectId, action, documentId) -> dict:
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
        permissions = (self.db.query(AccessPermission)
                       .filter(AccessPermission.userId == userId,
                               AccessPermission.projectId == projectId,
                               AccessPermission.accessType == action,
                               AccessPermission.expiryDate > datetime.now()).all())
        allowed = [p for p in permissions
                   if p.documentId is None or p.documentId == documentId]
        if not allowed:
            return self._result("denied", "No valid permission for this project and action")

        return self._result("granted", "Access granted")

    def getRecentDecisions(self, viewerId: str, limit: int = 20) -> dict:
        viewer = self.db.get(UserAccount, viewerId)
        if not viewer or viewer.role != "Supervisor":
            return {"result": "denied", "decisions": [],
                    "reason": "Only a supervisor can view the access log"}
        rows = (self.db.query(AccessDecision)
                .order_by(AccessDecision.id.desc()).limit(limit).all())
        return {"result": "ok", "reason": "OK",
                "decisions": [{"id": r.id, "decidedAt": r.decidedAt,
                               "userId": r.userId, "projectId": r.projectId,
                               "action": r.action, "decision": r.decision,
                               "reason": r.reason} for r in rows]}

    def _result(self, decision: str, reason: str) -> dict:
        return {"decision": decision, "reason": reason}