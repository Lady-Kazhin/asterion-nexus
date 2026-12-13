from datetime import datetime
from sqlalchemy.orm import Session
from components.integration.interface import IIntegrationService
from models import (StaffIdentity, IdentityConflict, Certification,
                    ClientApproval, Specialist, AssignmentAuthorisation)

class IntegrationService(IIntegrationService):
    """سیستم‌های HR، پروژه و کلاینت رو شبیه‌سازی می‌کنه (از دیتابیس می‌خونه)"""

    def __init__(self, db: Session):
        self.db = db

    def getIdentityStatus(self, userId: str) -> dict:
        identities = (self.db.query(StaffIdentity)
                      .filter(StaffIdentity.verifiedUserId == userId).all())
        if not identities:
            return {"status": "unknown",
                    "reason": "No staff record is linked to this user"}

        # قانون: staffId تکراری/متعارض تا حل نشدن، دسترسی رو می‌بنده
        for identity in identities:
            if identity.conflictId:
                conflict = self.db.get(IdentityConflict, identity.conflictId)
                if conflict and conflict.status != "resolved":
                    return {"status": "conflict",
                            "reason": "Duplicate or conflicting staff ID is unresolved"}

        if all(i.verificationStatus == "verified" for i in identities):
            return {"status": "verified", "reason": "Identity verified"}
        return {"status": "unverified", "reason": "Identity not yet verified"}

    def getCertifications(self, specialistId: str) -> list:
        certs = (self.db.query(Certification)
                 .filter(Certification.specialistId == specialistId).all())
        return [{"id": c.id, "certificationType": c.certificationType,
                 "validFrom": c.validFrom, "expiryDate": c.expiryDate}
                for c in certs]

    def getQualificationsForUser(self, userId: str) -> list:
        specialist = (self.db.query(Specialist)
                      .filter(Specialist.userId == userId).first())
        if not specialist:
            return []
        return self.getCertifications(specialist.specialistId)

    def verifyClientApproval(self, specialistId: str, projectId: str,
                             start: datetime, end: datetime) -> dict:
        approval = (self.db.query(ClientApproval)
                    .filter(ClientApproval.specialistId == specialistId,
                            ClientApproval.projectId == projectId,
                            ClientApproval.status == "approved",
                            ClientApproval.validFrom <= start,
                            ClientApproval.validUntil >= end)
                    .first())
        if approval:
            return {"approved": True, "approvalId": approval.approvalId}
        return {"approved": False, "approvalId": None}
    
    def updateAssignmentStatus(self, authorisationId: str, status: str) -> dict:
        if status not in ("active", "suspended"):
            return {"result": "rejected", "reason": "Status must be 'active' or 'suspended'"}
        assignment = self.db.get(AssignmentAuthorisation, authorisationId)
        if not assignment:
            return {"result": "rejected", "reason": "Assignment not found"}
        assignment.status = status
        self.db.commit()
        return {"result": "ok", "reason": "Assignment is now " + status}