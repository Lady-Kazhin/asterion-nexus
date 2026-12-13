import uuid
from datetime import datetime
from sqlalchemy import func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from components.document.interface import IDocumentService
from components.access.interface import IAccessService
from components.integration.interface import IIntegrationService
from models import (Document, DocumentVersion, Approval, UserAccount,
                    SiteApproval, TemporaryException, PartnerContribution,
                    ReusePermission, DocumentReuse, StaffIdentity,
                    AccessPermission, Project)

# فرض طراحی: برای انتشار حداقل این تعداد بازبین واجد شرایط باید تأیید کنن
REQUIRED_APPROVALS = 2
VERSION_TYPES = ("original", "regional", "translation")


class DocumentService(IDocumentService):

    # فلش‌های خط‌چین دیاگرام: Document از Access و Integration استفاده می‌کنه
    def __init__(self, db: Session, access: IAccessService,
                 integration: IIntegrationService):
        self.db = db
        self.access = access
        self.integration = integration

    def _reply(self, result: str, reason: str, **extra) -> dict:
        reply = {"result": result, "reason": reason}
        reply.update(extra)
        return reply

    # ------------------------------------------------------------
    # ثبت نسخه‌ی جدید
    # ------------------------------------------------------------
    def submitDocumentVersion(self, documentId, userId, versionType="original",
                              sourceVersionId=None, region=None, language=None) -> dict:
        document = self.db.get(Document, documentId)
        if not document:
            return self._reply("rejected", "Document not found")

        # ۱) مجوز نوشتن
        access = self.access.checkAccess(userId, document.projectId, "write", documentId)
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "No permission to update: " + access["reason"])

        # ۲) نوع نسخه و لینک به مبدأ دقیق
        if versionType not in VERSION_TYPES:
            return self._reply("rejected", "Unknown version type")

        if versionType == "original":
            if sourceVersionId:
                return self._reply("rejected",
                                   "An original version cannot have a source version")
        else:
            if not sourceVersionId:
                return self._reply("rejected",
                                   "Regional versions and translations need an exact source version")
            source = self.db.get(DocumentVersion, sourceVersionId)
            if not source or source.documentId != documentId:
                return self._reply("rejected", "Source version not found for this document")
            if source.status != "published":
                return self._reply("rejected", "Source version must be published")
            if versionType == "regional" and not region:
                return self._reply("rejected", "A regional version needs a region")
            if versionType == "translation" and not language:
                return self._reply("rejected", "A translation needs a language")

        # ۳) نسخه‌ی قبلی دست‌نخورده می‌مونه؛ فقط شماره‌ی بعدی ساخته می‌شه
        last = (self.db.query(func.max(DocumentVersion.versionNumber))
                .filter(DocumentVersion.documentId == documentId).scalar() or 0)

        version = DocumentVersion(
            versionId="V-" + uuid.uuid4().hex[:8], versionNumber=last + 1,
            status="in_review", region=region, language=language,
            versionType=versionType, documentId=documentId,
            createdBy=userId, derivedFromId=sourceVersionId)
        self.db.add(version)
        self.db.commit()
        return self._reply("ok", "Version submitted for review",
                           versionId=version.versionId, status=version.status,
                           versionNumber=version.versionNumber)

    # ------------------------------------------------------------
    # تأیید یا رد توسط بازبین
    # ------------------------------------------------------------
    def approveVersion(self, versionId, reviewerId, decision) -> dict:
        if decision not in ("approved", "rejected"):
            return self._reply("rejected", "Decision must be 'approved' or 'rejected'")

        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return self._reply("rejected", "Version not found")
        if version.status != "in_review":
            return self._reply("rejected", "This version is not waiting for review")

        # تعارض منافع: نویسنده نمی‌تونه بازبین نسخه‌ی خودش باشه
        if version.createdBy == reviewerId:
            return self._reply("rejected",
                               "A reviewer cannot review a version they authored")

        reviewer = self.db.get(UserAccount, reviewerId)
        if not reviewer or reviewer.role != "DocumentReviewer":
            return self._reply("rejected", "User is not an eligible reviewer")

        document = self.db.get(Document, version.documentId)
        access = self.access.checkAccess(reviewerId, document.projectId, "read",
                                         document.documentId)
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "Reviewer has no access: " + access["reason"])

        # هر بازبین فقط یک رأی برای هر نسخه
        already = (self.db.query(Approval)
                   .filter(Approval.versionId == versionId,
                           Approval.approvedBy == reviewerId).first())
        if already:
            return self._reply("rejected", "This reviewer has already decided on this version")

        self.db.add(Approval(approvalId="A-" + uuid.uuid4().hex[:8], decision=decision,
                             versionId=versionId, approvedBy=reviewerId))
        if decision == "rejected":
            version.status = "rejected"
        self.db.commit()
        return self._reply("ok", "Decision recorded", versionStatus=version.status)

    # ------------------------------------------------------------
    # انتشار
    # ------------------------------------------------------------
    def publishVersion(self, versionId, publisherId) -> dict:
        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return self._reply("rejected", "Version not found")
        if version.status != "in_review":
            return self._reply("rejected", "Only a version in review can be published")

        # مجوز انتشار: فقط Knowledge Steward
        publisher = self.db.get(UserAccount, publisherId)
        if not publisher or publisher.role != "KnowledgeSteward":
            return self._reply("rejected", "Only a Knowledge Steward can publish")

        document = self.db.get(Document, version.documentId)
        access = self.access.checkAccess(publisherId, document.projectId, "write",
                                         document.documentId)
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "No permission to publish: " + access["reason"])

        # تأیید بازبین‌ها برای همین نسخه
        approvals = self.db.query(Approval).filter(Approval.versionId == versionId).all()
        if any(a.decision == "rejected" for a in approvals):
            return self._reply("rejected", "A reviewer rejected this version")
        eligible = {a.approvedBy for a in approvals
                    if a.decision == "approved" and a.approvedBy != version.createdBy}
        if len(eligible) < REQUIRED_APPROVALS:
            return self._reply("rejected",
                               f"Needs {REQUIRED_APPROVALS} approvals from eligible reviewers "
                               f"for this exact version (has {len(eligible)})")

        # اعتبار نسخه‌ی مبدأ
        if version.derivedFromId:
            source = self.db.get(DocumentVersion, version.derivedFromId)
            if not source or source.status != "published":
                return self._reply("rejected", "The source version is no longer valid")

        # نسخه‌ی قبلیِ هم‌نوع جایگزین می‌شه (پاک نمی‌شه) و نسخه‌های وابسته علامت می‌خورن
        previous = (self.db.query(DocumentVersion)
                    .filter(DocumentVersion.documentId == version.documentId,
                            DocumentVersion.status == "published",
                            DocumentVersion.versionType == version.versionType,
                            DocumentVersion.region == version.region,
                            DocumentVersion.language == version.language,
                            DocumentVersion.versionId != version.versionId).all())
        flagged = []
        for old in previous:
            old.status = "superseded"
            related = (self.db.query(DocumentVersion)
                       .filter(DocumentVersion.derivedFromId == old.versionId,
                               DocumentVersion.status == "published").all())
            for r in related:
                r.status = "review_required"
                flagged.append(r.versionId)

        version.status = "published"
        self.db.commit()
        return self._reply("ok", "Version published", versionStatus="published",
                           flaggedForReview=flagged)

    # ------------------------------------------------------------
    # دیدن نسخه‌ها
    # ------------------------------------------------------------
    def getVersions(self, userId, documentId) -> dict:
        document = self.db.get(Document, documentId)
        if not document:
            return self._reply("rejected", "Document not found")
        access = self.access.checkAccess(userId, document.projectId, "read", documentId)
        if access["decision"] != "granted":
            # عمداً عنوان سند رو نشون نمی‌دیم (محرمانگی)
            return self._reply(access["decision"], access["reason"], versions=[])

        versions = (self.db.query(DocumentVersion)
                    .filter(DocumentVersion.documentId == documentId)
                    .order_by(DocumentVersion.versionNumber).all())
        return self._reply("ok", "OK", documentId=documentId, title=document.title,
                           versions=[{"versionId": v.versionId,
                                      "versionNumber": v.versionNumber,
                                      "versionType": v.versionType,
                                      "region": v.region, "language": v.language,
                                      "status": v.status,
                                      "derivedFromId": v.derivedFromId} for v in versions])

    
    # ------------------------------------------------------------
    # تأیید سایت و استثنای موقت
    # ------------------------------------------------------------
    # فرض طراحی: این نقش‌ها اختیار تأیید کار روی سایت رو دارن
    SITE_AUTHORISERS = ("Supervisor", "ProjectManager")

    def _check_site_authority(self, userId: str, projectId: str):
        """اگه کاربر اختیار نداشته باشه یه پاسخ خطا برمی‌گردونه، وگرنه None"""
        user = self.db.get(UserAccount, userId)
        if not user or user.role not in self.SITE_AUTHORISERS:
            return self._reply("rejected", "User has no authority to approve work at a site")
        access = self.access.checkAccess(userId, projectId, "write")
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "No permission: " + access["reason"])
        return None

    def approveForSite(self, versionId, siteId, authoriserId, validFrom, validUntil) -> dict:
        validFrom, validUntil = validFrom.replace(tzinfo=None), validUntil.replace(tzinfo=None)
        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return self._reply("rejected", "Version not found")
        if version.status != "published":
            return self._reply("rejected", "Only a published version can be approved for a site")
        if validUntil <= validFrom:
            return self._reply("rejected", "The end of validity must be after its start")

        document = self.db.get(Document, version.documentId)
        error = self._check_site_authority(authoriserId, document.projectId)
        if error:
            return error

        approval = SiteApproval(approvalId="SA-" + uuid.uuid4().hex[:8], siteId=siteId,
                                validFrom=validFrom, validUntil=validUntil,
                                status="active", versionId=versionId,
                                authorisedBy=authoriserId)
        self.db.add(approval)
        self.db.commit()
        return self._reply("ok", "Version approved for the site",
                           approvalId=approval.approvalId)

    def suspendForSite(self, versionId, siteId, authoriserId) -> dict:
        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return self._reply("rejected", "Version not found")
        document = self.db.get(Document, version.documentId)
        error = self._check_site_authority(authoriserId, document.projectId)
        if error:
            return error

        active = (self.db.query(SiteApproval)
                  .filter(SiteApproval.versionId == versionId,
                          SiteApproval.siteId == siteId,
                          SiteApproval.status == "active").all())
        if not active:
            return self._reply("rejected", "No active site approval to suspend")
        # فقط status عوض می‌شه؛ ردیف پاک نمی‌شه تا تاریخچه بمونه
        for a in active:
            a.status = "suspended"
        self.db.commit()
        return self._reply("ok", "Site approval suspended", suspendedCount=len(active))

    def authoriseException(self, versionId, authoriserId, siteId, permittedWork,
                           reason, authorityReference, validFrom, validUntil) -> dict:
        validFrom, validUntil = validFrom.replace(tzinfo=None), validUntil.replace(tzinfo=None)
        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return self._reply("rejected", "Version not found")
        if version.status != "published":
            return self._reply("rejected", "An exception can only apply to a published version")
        if validUntil <= validFrom:
            return self._reply("rejected", "The end of validity must be after its start")

        # باید دقیق ثبت بشه: چه کاری، چرا، به استناد چی
        if not (permittedWork.strip() and reason.strip() and authorityReference.strip()):
            return self._reply("rejected",
                               "Permitted work, reason and authority reference are required")

        document = self.db.get(Document, version.documentId)
        error = self._check_site_authority(authoriserId, document.projectId)
        if error:
            return error

        # قانون: استثنا هیچ‌وقت تعلیق ایمنی رو لغو نمی‌کنه
        suspended = (self.db.query(SiteApproval)
                     .filter(SiteApproval.versionId == versionId,
                             SiteApproval.siteId == siteId,
                             SiteApproval.status == "suspended").first())
        if suspended:
            return self._reply("rejected",
                               "A safety suspension is active for this site; "
                               "an exception cannot override it")

        exception = TemporaryException(
            exceptionId="TE-" + uuid.uuid4().hex[:8], siteId=siteId,
            permittedWork=permittedWork, reason=reason,
            authorityReference=authorityReference, validFrom=validFrom,
            validUntil=validUntil, status="active", versionId=versionId,
            authorisedBy=authoriserId)
        self.db.add(exception)
        self.db.commit()
        return self._reply("ok", "Temporary exception recorded",
                           exceptionId=exception.exceptionId, status="active")

    
    # ------------------------------------------------------------
    # پس‌گرفتن مشارکت شریک
    # ------------------------------------------------------------
    def withdrawContribution(self, contributionId, requesterId) -> dict:
        contribution = self.db.get(PartnerContribution, contributionId)
        if not contribution:
            return self._reply("rejected", "Contribution not found")
        if contribution.withdrawnAt is not None:
            return self._reply("rejected", "This contribution was already withdrawn")

        # هویت درخواست‌دهنده باید تأییدشده باشه
        identity = self.integration.getIdentityStatus(requesterId)
        if identity["status"] == "conflict":
            return self._reply("rejected", identity["reason"])
        if identity["status"] != "verified":
            return self._reply("pending", identity["reason"])

        # آیا این کاربر نماینده‌ی همین شریکه؟
        requester = self.db.get(UserAccount, requesterId)
        partner_record = (self.db.query(StaffIdentity)
                          .filter(StaffIdentity.verifiedUserId == requesterId,
                                  StaffIdentity.sourceSystem == contribution.partnerId)
                          .first())
        if (not requester or requester.role != "PartnerRepresentative"
                or partner_record is None):
            return self._reply("rejected", "User cannot act for this partner")

        # فقط زمان پس‌گرفتن ثبت می‌شه؛ هیچ ردیفی پاک نمی‌شه
        contribution.withdrawnAt = datetime.now()

        # پروژه‌هایی که از این نسخه استفاده کرده بودن
        reuses = (self.db.query(DocumentReuse)
                  .filter(DocumentReuse.versionId == contribution.versionId).all())
        affected = sorted({r.projectId for r in reuses})

        # مدیران این پروژه‌ها (اطلاع‌رسانی شبیه‌سازی می‌شه: فقط برمی‌گردونیم)
        managers = []
        for projectId in affected:
            permissions = (self.db.query(AccessPermission)
                           .filter(AccessPermission.projectId == projectId).all())
            for p in permissions:
                user = self.db.get(UserAccount, p.userId)
                if user and user.role == "ProjectManager" and user.userId not in managers:
                    managers.append(user.userId)

        self.db.commit()
        return self._reply("ok", "Contribution withdrawn; new reuse is blocked",
                           affectedProjects=affected, notifiedManagers=managers)

    # ------------------------------------------------------------
    # ثبت استفاده‌ی مجدد
    # ------------------------------------------------------------
    def recordReuse(self, userId, targetProjectId, versionId, section=None) -> dict:
        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return self._reply("rejected", "Version not found")
        if version.status != "published":
            return self._reply("rejected", "Only a published version can be reused")

        document = self.db.get(Document, version.documentId)
        target = self.db.get(Project, targetProjectId)
        if not target:
            return self._reply("rejected", "Target project not found")
        if targetProjectId == document.projectId:
            return self._reply("rejected", "The target is the document's own project")

        # ۱) مجوز کاربر روی پروژه‌ی مقصد
        access = self.access.checkAccess(userId, targetProjectId, "write")
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "No permission on target project: " + access["reason"])

        # ۲) شریک این بخش رو پس نگرفته باشه
        withdrawn = (self.db.query(PartnerContribution)
                     .filter(PartnerContribution.versionId == versionId,
                             PartnerContribution.withdrawnAt.isnot(None)).all())
        for c in withdrawn:
            if section is None or c.sectionReference == section:
                return self._reply("rejected",
                                   "A partner withdrew this content; new reuse is blocked")

        # ۳) محدودیت کلاینت: فرض طراحی، استفاده بین کلاینت‌های مختلف مجاز نیست
        source_project = self.db.get(Project, document.projectId)
        if source_project.clientId != target.clientId:
            return self._reply("rejected", "Client restrictions do not allow this reuse")

        # ۴) اجازه‌ی صاحب سند، هنوز معتبر
        permission = None
        permissions = (self.db.query(ReusePermission)
                       .filter(ReusePermission.versionId == versionId,
                               ReusePermission.projectId == targetProjectId,
                               ReusePermission.status == "active",
                               ReusePermission.validUntil > datetime.now()).all())
        for p in permissions:
            if p.approvedScope == "whole" or p.approvedScope == section:
                permission = p
                break
        if permission is None:
            return self._reply("rejected", "The owner has not permitted this reuse")

        # ۵) فقط اولین استفاده شمرده می‌شه
        existing = (self.db.query(DocumentReuse)
                    .filter(DocumentReuse.projectId == targetProjectId,
                            DocumentReuse.versionId == versionId).first())
        if existing:
            return self._reply("ok", "Already recorded; not counted again", counted=False)

        try:
            self.db.add(DocumentReuse(reuseId="R-" + uuid.uuid4().hex[:8],
                                      projectId=targetProjectId, versionId=versionId,
                                      permissionId=permission.permissionId))
            self.db.commit()
        except IntegrityError:
            # اگه هم‌زمان یه درخواست دیگه ثبتش کرده باشه، قید یکتایی دیتابیس جلوش رو می‌گیره
            self.db.rollback()
            return self._reply("ok", "Already recorded; not counted again", counted=False)
        return self._reply("ok", "First use recorded", counted=True)

    
    # ------------------------------------------------------------
    # سوال‌های Inspection از Document
    # ------------------------------------------------------------
    def checkProcedureForSite(self, versionId, siteId, at, forEvidence=False) -> dict:
        at = at.replace(tzinfo=None)
        version = self.db.get(DocumentVersion, versionId)
        if not version:
            return {"valid": False, "reason": "Procedure version not found"}

        # برای کار جدید فقط نسخه‌ی منتشرشده؛ برای شواهد قدیمی نسخه‌های جایگزین‌شده هم قبوله
        allowed = ("published", "superseded", "review_required") if forEvidence else ("published",)
        if version.status not in allowed:
            return {"valid": False, "reason": "Procedure version is not currently published"}

        # تعلیق ایمنی هر چیزی رو برای کار جدید می‌بنده
        if not forEvidence:
            suspended = (self.db.query(SiteApproval)
                         .filter(SiteApproval.versionId == versionId,
                                 SiteApproval.siteId == siteId,
                                 SiteApproval.status == "suspended").first())
            if suspended:
                return {"valid": False,
                        "reason": "A safety suspension applies to this procedure at the site"}

        statuses = ("active", "suspended") if forEvidence else ("active",)
        approval = (self.db.query(SiteApproval)
                    .filter(SiteApproval.versionId == versionId,
                            SiteApproval.siteId == siteId,
                            SiteApproval.status.in_(statuses),
                            SiteApproval.validFrom <= at,
                            SiteApproval.validUntil >= at).first())
        if approval:
            return {"valid": True, "siteApprovalId": approval.approvalId,
                    "exceptionId": None, "reason": "Approved for the site"}

        exception = (self.db.query(TemporaryException)
                     .filter(TemporaryException.versionId == versionId,
                             TemporaryException.siteId == siteId,
                             TemporaryException.status.in_(statuses),
                             TemporaryException.validFrom <= at,
                             TemporaryException.validUntil >= at).first())
        if exception:
            return {"valid": True, "siteApprovalId": None,
                    "exceptionId": exception.exceptionId,
                    "reason": "Covered by a temporary exception"}

        return {"valid": False,
                "reason": "Not approved for this site and time, and no valid temporary exception"}

    def getGuidanceForSite(self, projectId, siteId, at) -> list:
        guidance = []
        documents = self.db.query(Document).filter(Document.projectId == projectId).all()
        for document in documents:
            versions = (self.db.query(DocumentVersion)
                        .filter(DocumentVersion.documentId == document.documentId,
                                DocumentVersion.status == "published").all())
            for v in versions:
                basis = self.checkProcedureForSite(v.versionId, siteId, at)
                if basis["valid"]:
                    guidance.append({"versionId": v.versionId,
                                     "documentId": document.documentId,
                                     "title": document.title,
                                     "versionNumber": v.versionNumber,
                                     "siteApprovalId": basis["siteApprovalId"],
                                     "exceptionId": basis["exceptionId"]})
        return guidance