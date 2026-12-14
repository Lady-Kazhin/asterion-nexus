import uuid
from datetime import datetime, timedelta, time
from typing import List, Optional
from sqlalchemy.orm import Session
from components.inspection.interface import IInspectionService
from components.document.interface import IDocumentService
from components.access.interface import IAccessService
from components.integration.interface import IIntegrationService
from models import (Inspection, InspectionDownload, InspectionStep,
                    AssignmentAuthorisation, ReportVersion, SignedReport,
                    InspectionSubmission, SyncReview, UserAccount)
from models.inspection import (download_version, download_certification,
                               download_site_approval, download_exception,
                               step_certification, report_version_step,
                               sync_review_step)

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

    def _assignment(self, userId, projectId, siteId, at, evidence=False):
        # مأموریتی که این مهندس رو برای این سایت و زمان مجاز می‌کنه.
        # برای مرحله‌ی دیررسیده‌ی آفلاین (evidence=True)، تعلیق بعدی مانع ثبت نمی‌شه
        # و موقع ارسال توی بازبینی دیده می‌شه
        statuses = ("active", "suspended") if evidence else ("active",)
        return (self.db.query(AssignmentAuthorisation)
                .filter(AssignmentAuthorisation.assignedEngineer == userId,
                        AssignmentAuthorisation.projectId == projectId,
                        AssignmentAuthorisation.siteId == siteId,
                        AssignmentAuthorisation.status.in_(statuses),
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

        # مرحله‌ی دیررسیده‌ی آفلاین (بیشتر از ۳۰ ثانیه قبل) با قانون «شواهد» بررسی می‌شه:
        # تعلیق یا اصلاحیه‌ی بعدی مانع ثبت نمی‌شه و موقع ارسال دیده می‌شه
        late = bool(downloadId) and completedAt < datetime.now() - timedelta(seconds=30)

        # مأموریت و گواهی در لحظه‌ی انجام مرحله
        assignment = self._assignment(userId, inspection.projectId,
                                      inspection.siteId, completedAt, evidence=late)
        if not assignment:
            return self._reply("rejected",
                               "No valid assignment for this engineer at the time of the step")
        certs = self._valid_certs(userId, completedAt)
        if not certs:
            return self._reply("rejected", "No valid certification at the time of the step")

        # روش: تأیید سایت یا استثنای معتبر (از کامپوننت Document)
        basis = self.documents.checkProcedureForSite(versionId, inspection.siteId,
                                                     completedAt, forEvidence=late)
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

    # ---------------- ارسال بازرسی بعد از اتصال ----------------
    def submitInspection(self, submissionId, inspectionId, userId, downloadId,
                         stepIds) -> dict:
        inspection = self.db.get(Inspection, inspectionId)
        if not inspection:
            return self._reply("rejected", "Inspection not found")

        # ۱) ارسال تکراری: همون شناسه = همون ارسال؛ چیزی دوباره ساخته نمی‌شه
        existing = self.db.get(InspectionSubmission, submissionId)
        if existing:
            if existing.inspectionId != inspectionId:
                return self._reply("rejected",
                                   "This submission ID was used for a different inspection")
            return self._reply("ok", "Already received; nothing was duplicated",
                               duplicate=True, submissionStatus=existing.status,
                               reportVersionId=existing.reportVersionId)

        error = self._check_identity(userId)
        if error:
            return error
        access = self.access.checkAccess(userId, inspection.projectId, "read")
        if access["decision"] != "granted":
            return self._reply("rejected", "No access: " + access["reason"])

        # ۲) مرحله‌ها باید وجود داشته باشن، مال همین بازرسی و همین مهندس باشن
        if not stepIds:
            return self._reply("rejected", "There are no steps to submit")
        steps = (self.db.query(InspectionStep)
                 .filter(InspectionStep.stepId.in_(stepIds)).all())
        if (len(steps) != len(set(stepIds))
                or any(s.inspectionId != inspectionId or s.completedBy != userId
                       for s in steps)):
            return self._reply("rejected",
                               "Every step must exist, belong to this inspection "
                               "and be completed by the submitter")

        # ۳) بررسی تغییرات بعد از اتصال
        now = datetime.now()
        reasons, affected = [], []
        guidance_changed = False
        assignment_changed = False
        for s in steps:
            basis = self.documents.checkProcedureForSite(s.versionId, inspection.siteId, now)
            assignment = self.db.get(AssignmentAuthorisation, s.authorisationId)
            guidance_problem = not basis["valid"]
            assignment_problem = assignment is None or assignment.status != "active"
            if guidance_problem:
                guidance_changed = True
                reasons.append("Step " + s.stepId + ": " + basis["reason"])
            if assignment_problem:
                assignment_changed = True
                reasons.append("Step " + s.stepId + ": the assignment is no longer active")
            if guidance_problem or assignment_problem:
                affected.append(s.stepId)

        # تیم دیگه‌ای همین بازرسی رو ویرایش کرده؟
        other_team = (self.db.query(InspectionStep)
                      .filter(InspectionStep.inspectionId == inspectionId,
                              InspectionStep.completedBy != userId).first())
        conflicting = other_team is not None
        if conflicting:
            reasons.append("Another team has also recorded steps for this inspection")

        needs_review = guidance_changed or assignment_changed or conflicting

        # ۴) نسخه‌ی جدید گزارش؛ به نسخه‌ی قبلی لینک می‌شه و جایگزینش نمی‌شه
        previous = (self.db.query(ReportVersion)
                    .filter(ReportVersion.inspectionId == inspectionId)
                    .order_by(ReportVersion.createdAt.desc()).first())
        report = ReportVersion(reportVersionId="RV-" + uuid.uuid4().hex[:8],
                               inspectionId=inspectionId,
                               derivedFromId=previous.reportVersionId if previous else None)
        self.db.add(report)
        self.db.flush()
        for s in steps:
            self.db.execute(report_version_step.insert().values(
                reportVersionId=report.reportVersionId, stepId=s.stepId))

        # ۵) ثبت ارسال، و در صورت نیاز بازبینی (مدارک اصلی دست‌نخورده می‌مونن)
        submission = InspectionSubmission(
            submissionId=submissionId, inspectionId=inspectionId,
            reportVersionId=report.reportVersionId,
            status="under_review" if needs_review else "accepted")
        self.db.add(submission)
        self.db.flush()

        if needs_review:
            review = SyncReview(reviewId="SR-" + uuid.uuid4().hex[:8],
                                guidanceChanged=guidance_changed,
                                assignmentChanged=assignment_changed,
                                reason="; ".join(reasons),
                                inspectionId=inspectionId, submissionId=submissionId)
            self.db.add(review)
            self.db.flush()
            for stepId in affected:
                self.db.execute(sync_review_step.insert().values(
                    reviewId=review.reviewId, stepId=stepId))

        inspection.syncStatus = "needs_review" if needs_review else "synced"
        self.db.commit()
        return self._reply(
            "ok",
            "Submission received and referred for review" if needs_review
            else "Submission received and accepted",
            duplicate=False, submissionStatus=submission.status,
            reportVersionId=report.reportVersionId,
            reviewNeeded=needs_review, issues=reasons)

    # ---------------- امضای گزارش ----------------
    def signReport(self, reportVersionId, signerId, signatureReference) -> dict:
        report = self.db.get(ReportVersion, reportVersionId)
        if not report:
            return self._reply("rejected", "Report version not found")

        signer = self.db.get(UserAccount, signerId)
        if not signer or signer.role != "ClientRepresentative":
            return self._reply("rejected",
                               "Only the client's authorised representative can sign")
        inspection = self.db.get(Inspection, report.inspectionId)
        access = self.access.checkAccess(signerId, inspection.projectId, "read")
        if access["decision"] != "granted":
            return self._reply("rejected", "No access: " + access["reason"])
        if not signatureReference.strip():
            return self._reply("rejected", "A signature reference is required")

        # امضای قبلی هیچ‌وقت عوض نمی‌شه
        already = (self.db.query(SignedReport)
                   .filter(SignedReport.reportVersionId == reportVersionId).first())
        if already:
            return self._reply("rejected",
                               "This report version is already signed and cannot be changed")

        self.db.add(SignedReport(signatureReference=signatureReference, immutable=True,
                                 reportVersionId=reportVersionId, signedBy=signerId))
        self.db.commit()
        return self._reply("ok", "Report signed and locked",
                           reportVersionId=reportVersionId)

    # ---------------- لیست نسخه‌های گزارش ----------------
    def getReports(self, inspectionId, userId) -> dict:
        inspection = self.db.get(Inspection, inspectionId)
        if not inspection:
            return self._reply("rejected", "Inspection not found")
        access = self.access.checkAccess(userId, inspection.projectId, "read")
        if access["decision"] != "granted":
            return self._reply(access["decision"], access["reason"], reports=[])

        result = []
        versions = (self.db.query(ReportVersion)
                    .filter(ReportVersion.inspectionId == inspectionId)
                    .order_by(ReportVersion.createdAt).all())
        for r in versions:
            step_ids = [row.stepId for row in self.db.execute(
                report_version_step.select().where(
                    report_version_step.c.reportVersionId == r.reportVersionId))]
            signed = (self.db.query(SignedReport)
                      .filter(SignedReport.reportVersionId == r.reportVersionId).first())
            submission = (self.db.query(InspectionSubmission)
                          .filter(InspectionSubmission.reportVersionId == r.reportVersionId).first())
            result.append({
                "reportVersionId": r.reportVersionId, "derivedFromId": r.derivedFromId,
                "stepCount": len(step_ids), "signed": signed is not None,
                "signedBy": signed.signedBy if signed else None,
                "signatureReference": signed.signatureReference if signed else None,
                "submissionId": submission.submissionId if submission else None,
                "submissionStatus": submission.status if submission else None})
        return self._reply("ok", "OK", reports=result)

    # ---------------- لیست بازبینی‌ها ----------------
    def getSyncReviews(self, inspectionId, userId) -> dict:
        inspection = self.db.get(Inspection, inspectionId)
        if not inspection:
            return self._reply("rejected", "Inspection not found")
        access = self.access.checkAccess(userId, inspection.projectId, "read")
        if access["decision"] != "granted":
            return self._reply(access["decision"], access["reason"], reviews=[])

        rows = (self.db.query(SyncReview)
                .filter(SyncReview.inspectionId == inspectionId)
                .order_by(SyncReview.checkedAt).all())
        reviews = []
        for r in rows:
            step_ids = [row.stepId for row in self.db.execute(
                sync_review_step.select().where(sync_review_step.c.reviewId == r.reviewId))]
            reviews.append({"reviewId": r.reviewId, "submissionId": r.submissionId,
                            "guidanceChanged": r.guidanceChanged,
                            "assignmentChanged": r.assignmentChanged,
                            "decision": r.decision, "reason": r.reason,
                            "reviewedBy": r.reviewedBy, "stepIds": step_ids})
        return self._reply("ok", "OK", reviews=reviews)

    # ---------------- تصمیم بازبین ----------------
    def reviewSyncConflict(self, reviewId, reviewerId, decision, reason) -> dict:
        review = self.db.get(SyncReview, reviewId)
        if not review:
            return self._reply("rejected", "Review not found")
        if review.decision is not None:
            return self._reply("rejected", "This review already has a decision")
        if decision not in ("accept", "consolidate"):
            return self._reply("rejected", "Decision must be 'accept' or 'consolidate'")
        if not reason.strip():
            return self._reply("rejected", "A reason is required")

        reviewer = self.db.get(UserAccount, reviewerId)
        if not reviewer or reviewer.role != "Supervisor":
            return self._reply("rejected", "Only an authorised supervisor can review this")
        error = self._check_identity(reviewerId)
        if error:
            return error
        inspection = self.db.get(Inspection, review.inspectionId)
        access = self.access.checkAccess(reviewerId, inspection.projectId, "write")
        if access["decision"] != "granted":
            return self._reply("rejected", "No permission: " + access["reason"])

        # استقلال بازبین: نباید خودش اون مرحله‌ها رو انجام داده باشه
        submission = self.db.get(InspectionSubmission, review.submissionId)
        report_step_ids = [row.stepId for row in self.db.execute(
            report_version_step.select().where(
                report_version_step.c.reportVersionId == submission.reportVersionId))]
        authors = {s.completedBy for s in self.db.query(InspectionStep)
                   .filter(InspectionStep.stepId.in_(report_step_ids)).all()}
        if reviewerId in authors:
            return self._reply("rejected",
                               "A reviewer cannot review steps they completed themselves")

        new_report_id = None
        signature_required = False
        if decision == "consolidate":
            # همه‌ی مرحله‌های بازرسی (از همه‌ی تیم‌ها) توی یه نسخه‌ی جدید
            all_steps = (self.db.query(InspectionStep)
                         .filter(InspectionStep.inspectionId == review.inspectionId)
                         .order_by(InspectionStep.completedAt).all())
            new_report = ReportVersion(reportVersionId="RV-" + uuid.uuid4().hex[:8],
                                       inspectionId=review.inspectionId,
                                       derivedFromId=submission.reportVersionId)
            self.db.add(new_report)
            self.db.flush()
            for s in all_steps:
                self.db.execute(report_version_step.insert().values(
                    reportVersionId=new_report.reportVersionId, stepId=s.stepId))
            new_report_id = new_report.reportVersionId

            # آیا نسخه‌ای از این زنجیره قبلاً امضا شده؟ پس امضای جدید لازمه
            cursor = submission.reportVersionId
            while cursor and not signature_required:
                signature_required = (self.db.query(SignedReport)
                                      .filter(SignedReport.reportVersionId == cursor)
                                      .first() is not None)
                parent = self.db.get(ReportVersion, cursor)
                cursor = parent.derivedFromId if parent else None

        # مدارک اصلی دست‌نخورده می‌مونن؛ فقط تصمیم و دلیل اضافه می‌شه
        review.decision = decision
        review.reviewedBy = reviewerId
        review.reason = (review.reason or "") + " | Reviewer: " + reason
        submission.status = "accepted" if decision == "accept" else "consolidated"

        still_pending = (self.db.query(SyncReview)
                         .filter(SyncReview.inspectionId == review.inspectionId,
                                 SyncReview.reviewId != reviewId,
                                 SyncReview.decision.is_(None)).first())
        inspection.syncStatus = "needs_review" if still_pending else "synced"
        self.db.commit()
        return self._reply("ok", "Review decision recorded", decision=decision,
                           newReportVersionId=new_report_id,
                           newSignatureRequired=signature_required)