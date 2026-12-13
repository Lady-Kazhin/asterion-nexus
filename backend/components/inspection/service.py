import uuid
from datetime import datetime, timedelta, time
from typing import Optional
from sqlalchemy.orm import Session
from components.inspection.interface import IInspectionService
from components.document.interface import IDocumentService
from components.access.interface import IAccessService
from components.integration.interface import IIntegrationService
from models import (Inspection, InspectionDownload, InspectionStep,
                    AssignmentAuthorisation)
from models.inspection import (download_version, download_certification,
                               download_site_approval, download_exception,
                               step_certification)

# فرض طراحی: حداکثر مدت کار آفلاین بعد از هر دانلود
OFFLINE_DAYS = 7


class InspectionService(IInspectionService):

    # فلش‌های خط‌چین دیاگرام: Inspection از Document، Access و Integration استفاده می‌کنه
    def __init__(self, db: Session, documents: IDocumentService,
                 access: IAccessService, integration: IIntegrationService):
        self.db = db
        self.documents = documents
        self.access = access
        self.integration = integration

    # ---------------- ابزارهای کوچک ----------------
    def _reply(self, result: str, reason: str, **extra) -> dict:
        reply = {"result": result, "reason": reason}
        reply.update(extra)
        return reply

    def _assignment(self, userId, projectId, siteId, at):
        # مأموریت فعالی که این مهندس رو برای این سایت و زمان مجاز می‌کنه
        return (self.db.query(AssignmentAuthorisation)
                .filter(AssignmentAuthorisation.assignedEngineer == userId,
                        AssignmentAuthorisation.projectId == projectId,
                        AssignmentAuthorisation.siteId == siteId,
                        AssignmentAuthorisation.status == "active",
                        AssignmentAuthorisation.validFrom <= at,
                        AssignmentAuthorisation.validUntil >= at).first())

    def _valid_certs(self, userId, at) -> list:
        certs = self.integration.getQualificationsForUser(userId)
        return [c for c in certs if c["validFrom"] <= at.date() <= c["expiryDate"]]

    def _check_identity(self, userId):
        identity = self.integration.getIdentityStatus(userId)
        if identity["status"] == "conflict":
            return self._reply("rejected", identity["reason"])
        if identity["status"] != "verified":
            return self._reply("pending", identity["reason"])
        return None

    # ---------------- دانلود برای کار آفلاین ----------------
    def downloadInspection(self, inspectionId, engineerId) -> dict:
        inspection = self.db.get(Inspection, inspectionId)
        if not inspection:
            return self._reply("rejected", "Inspection not found")
        now = datetime.now()

        # ۱) هویت
        error = self._check_identity(engineerId)
        if error:
            return error

        # ۲) دسترسی به پروژه
        access = self.access.checkAccess(engineerId, inspection.projectId, "read")
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "No access: " + access["reason"])

        # ۳) مأموریت معتبر
        assignment = self._assignment(engineerId, inspection.projectId,
                                      inspection.siteId, now)
        if not assignment:
            return self._reply("rejected",
                               "No active assignment for this inspection "
                               "(it may be suspended or expired)")

        # ۴) گواهی معتبر
        certs = self._valid_certs(engineerId, now)
        if not certs:
            return self._reply("rejected", "No valid certification")

        # ۵) روش تأییدشده برای سایت (از کامپوننت Document)
        guidance = self.documents.getGuidanceForSite(inspection.projectId,
                                                     inspection.siteId, now)
        if not guidance:
            return self._reply("rejected",
                               "No procedure is approved for this site "
                               "(or a safety suspension applies)")

        # مهلت آفلاین = کمترین مقدار از: پایان مأموریت، انقضای گواهی، حداکثر روز مجاز
        cert_end = max(datetime.combine(c["expiryDate"], time.max) for c in certs)
        offline_until = min(assignment.validUntil, cert_end,
                            now + timedelta(days=OFFLINE_DAYS))

        download = InspectionDownload(
            downloadId="DL-" + uuid.uuid4().hex[:8], downloadedAt=now,
            offlineValidUntil=offline_until, inspectionId=inspectionId,
            downloadedBy=engineerId, authorisationId=assignment.authorisationId)
        self.db.add(download)
        self.db.flush()

        # شواهد دانلود: کدوم نسخه‌ها، تأییدها، استثناها و گواهی‌ها
        for g in guidance:
            self.db.execute(download_version.insert().values(
                downloadId=download.downloadId, versionId=g["versionId"]))
            if g["siteApprovalId"]:
                self.db.execute(download_site_approval.insert().values(
                    downloadId=download.downloadId, siteApprovalId=g["siteApprovalId"]))
            if g["exceptionId"]:
                self.db.execute(download_exception.insert().values(
                    downloadId=download.downloadId, exceptionId=g["exceptionId"]))
        for c in certs:
            self.db.execute(download_certification.insert().values(
                downloadId=download.downloadId, certificationId=c["id"]))
        self.db.commit()

        return self._reply("ok", "Inspection downloaded",
                           downloadId=download.downloadId,
                           offlineValidUntil=offline_until,
                           guidance=guidance,
                           authorisation={"authorisationId": assignment.authorisationId,
                                          "permittedWork": assignment.permittedWork,
                                          "validUntil": assignment.validUntil},
                           certifications=certs)

    # ---------------- ثبت یک مرحله ----------------
    def recordInspectionStep(self, inspectionId, stepId, userId, versionId,
                             observations, completedAt,
                             downloadId: Optional[str] = None) -> dict:
        completedAt = completedAt.replace(tzinfo=None)
        inspection = self.db.get(Inspection, inspectionId)
        if not inspection:
            return self._reply("rejected", "Inspection not found")

        error = self._check_identity(userId)
        if error:
            return error

        # ارسال دوباره‌ی همون مرحله، رکورد تکراری نمی‌سازه
        existing = self.db.get(InspectionStep, stepId)
        if existing:
            if existing.inspectionId == inspectionId and existing.completedBy == userId:
                return self._reply("ok", "Step already recorded", stepId=stepId)
            return self._reply("rejected", "This step ID is already used")

        # اگه مرحله با دانلود آفلاین انجام شده: مهلت آفلاین نباید گذشته باشه
        if downloadId:
            download = self.db.get(InspectionDownload, downloadId)
            if (not download or download.inspectionId != inspectionId
                    or download.downloadedBy != userId):
                return self._reply("rejected",
                                   "Download not found for this engineer and inspection")
            if completedAt > download.offlineValidUntil:
                return self._reply("rejected",
                                   "The offline authorisation had expired "
                                   "when this step was completed")
            downloaded = [row.versionId for row in self.db.execute(
                download_version.select().where(
                    download_version.c.downloadId == downloadId))]
            if versionId not in downloaded:
                return self._reply("rejected",
                                   "This procedure version was not part of the download")

        # مأموریت و گواهی در لحظه‌ی انجام مرحله
        assignment = self._assignment(userId, inspection.projectId,
                                      inspection.siteId, completedAt)
        if not assignment:
            return self._reply("rejected",
                               "No valid assignment for this engineer at the time of the step")
        certs = self._valid_certs(userId, completedAt)
        if not certs:
            return self._reply("rejected", "No valid certification at the time of the step")

        # روش: تأیید سایت یا استثنای معتبر (از کامپوننت Document)
        basis = self.documents.checkProcedureForSite(versionId, inspection.siteId, completedAt)
        if not basis["valid"]:
            return self._reply("rejected", basis["reason"])

        step = InspectionStep(
            stepId=stepId, observations=observations, completedAt=completedAt,
            status="completed", inspectionId=inspectionId, versionId=versionId,
            authorisationId=assignment.authorisationId, completedBy=userId,
            downloadId=downloadId, siteApprovalId=basis["siteApprovalId"],
            exceptionId=basis["exceptionId"])
        self.db.add(step)
        self.db.flush()
        for c in certs:
            self.db.execute(step_certification.insert().values(
                stepId=stepId, certificationId=c["id"]))
        self.db.commit()
        return self._reply("ok", "Step recorded with its evidence", stepId=stepId,
                           versionId=versionId,
                           authorisationId=assignment.authorisationId,
                           siteApprovalId=basis["siteApprovalId"],
                           exceptionId=basis["exceptionId"])

    # ---------------- دیدن بازرسی ----------------
    def getInspection(self, inspectionId, userId) -> dict:
        inspection = self.db.get(Inspection, inspectionId)
        if not inspection:
            return self._reply("rejected", "Inspection not found")
        access = self.access.checkAccess(userId, inspection.projectId, "read")
        if access["decision"] != "granted":
            # عمداً هیچ جزئیاتی نشون نمی‌دیم (محرمانگی)
            return self._reply(access["decision"], access["reason"], steps=[])

        steps = (self.db.query(InspectionStep)
                 .filter(InspectionStep.inspectionId == inspectionId)
                 .order_by(InspectionStep.completedAt).all())
        return self._reply("ok", "OK", inspectionId=inspectionId,
                           siteId=inspection.siteId, syncStatus=inspection.syncStatus,
                           steps=[{"stepId": s.stepId, "observations": s.observations,
                                   "completedAt": s.completedAt, "status": s.status,
                                   "versionId": s.versionId,
                                   "authorisationId": s.authorisationId,
                                   "siteApprovalId": s.siteApprovalId,
                                   "exceptionId": s.exceptionId,
                                   "downloadId": s.downloadId,
                                   "completedBy": s.completedBy} for s in steps])