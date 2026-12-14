import sys
from datetime import datetime, date, timedelta
from database import SessionLocal, Base, engine
import models as m


def seed():
    # اگه با --reset اجرا بشه، همه‌ی جدول‌های قدیمی رو پاک و دوباره می‌سازه
    if "--reset" in sys.argv:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    if db.query(m.UserAccount).first():
        print("Data already exists - seed skipped")
        db.close()
        return

    now = datetime.now()
    year = now + timedelta(days=365)

    # ---------- کلاینت‌ها، پروژه‌ها، سند ----------
    db.add_all([m.Client(clientId="C1", name="Alpha Energy"),
                m.Client(clientId="C2", name="Beta Rail")])
    db.commit()
    db.add_all([
        m.Project(projectId="P1", name="Pipeline Inspection", clientId="C1"),
        m.Project(projectId="P2", name="Bridge Survey", clientId="C2"),
        m.Project(projectId="P3", name="Refinery Audit", clientId="C1")])
    db.commit()
    db.add(m.Document(documentId="D1", title="Pressure Test Procedure", projectId="P1"))
    db.commit()

    # ---------- کاربران (هر ردیف: شناسه، اسم، نقش) ----------
    users = [
        ("u_pm", "Priya Manager", "ProjectManager"),
        ("u_eng", "Eli Engineer", "Engineer"),
        ("u_spec1", "Sam Specialist", "Specialist"),
        ("u_spec2", "Nora Specialist", "Specialist"),
        ("u_steward", "Kim Steward", "KnowledgeSteward"),
        ("u_rev", "Rae Reviewer", "DocumentReviewer"),
        ("u_rev2", "Ray Reviewer", "DocumentReviewer"),
        ("u_auth", "Alex Author", "Author"),
        ("u_sup", "Sid Supervisor", "Supervisor"),
        ("u_dup", "Dana Duplicate", "Engineer"),
        ("u_partner", "Pat Partner", "PartnerRepresentative"),
        ("u_client", "Cleo Client", "ClientRepresentative"),
    ]
    db.add_all([m.UserAccount(userId=u, name=n, role=r) for u, n, r in users])
    db.commit()

    # ---------- هویت‌ها ----------
    # همه تأییدشده‌ان، به جز u_dup (شماره‌ی تکراری) و u_partner (هویتش از سیستم شریکه)
    for u, _, _ in users:
        if u not in ("u_dup", "u_partner"):
            db.add(m.StaffIdentity(staffId="HR-" + u, sourceSystem="HR",
                                   verificationStatus="verified", verifiedUserId=u))
    db.add(m.StaffIdentity(staffId="PX-1", sourceSystem="PARTNER-1",
                           verificationStatus="verified", verifiedUserId="u_partner"))
    db.add(m.IdentityConflict(conflictId="IC1", status="open"))
    db.commit()
    db.add_all([
        m.StaffIdentity(staffId="E-100", sourceSystem="HR",
                        verificationStatus="conflict",
                        verifiedUserId="u_dup", conflictId="IC1"),
        m.StaffIdentity(staffId="E-100", sourceSystem="AcquiredOffice",
                        verificationStatus="conflict",
                        verifiedUserId="u_dup", conflictId="IC1")])
    db.commit()

    # ---------- مجوزهای دسترسی ----------
    def permit(user, project, actions):
        for act in actions:
            db.add(m.AccessPermission(accessType=act, expiryDate=year,
                                      userId=user, projectId=project))

    permit("u_pm", "P1", ("read", "write"))
    permit("u_pm", "P3", ("read", "write"))
    permit("u_eng", "P1", ("read",))
    permit("u_dup", "P1", ("read",))
    permit("u_auth", "P1", ("read", "write"))
    permit("u_rev", "P1", ("read",))
    permit("u_rev2", "P1", ("read",))
    permit("u_client", "P1", ("read",))
    permit("u_sup", "P1", ("read", "write"))
    for pid in ("P1", "P2", "P3"):
        permit("u_steward", pid, ("read", "write"))
    db.commit()

    # ---------- متخصص‌ها ----------
    db.add_all([
        m.Specialist(specialistId="S1", skills="welding,pressure-testing", userId="u_spec1"),
        m.Specialist(specialistId="S2", skills="welding,ndt", userId="u_spec2")])
    db.commit()

    # گواهی S1 در ۱۵ ژانویه ۲۰۲۷ تموم می‌شه
    db.add_all([
        m.Certification(certificationType="Welding Level 2", validFrom=date(2025, 1, 1),
                        expiryDate=date(2027, 1, 15), specialistId="S1"),
        m.Certification(certificationType="Welding Level 2", validFrom=date(2025, 1, 1),
                        expiryDate=date(2028, 12, 31), specialistId="S2")])

    # تأیید کلاینت: S1 برای P1، و S2 فقط برای P2
    db.add_all([
        m.ClientApproval(approvalId="CA1", status="approved", validFrom=now,
                         validUntil=year, specialistId="S1", clientId="C1", projectId="P1"),
        m.ClientApproval(approvalId="CA2", status="approved", validFrom=now,
                         validUntil=year, specialistId="S2", clientId="C2", projectId="P2")])

    # در دسترس بودن: ۵۹ روز آینده، ساعت ۸ تا ۱۷
    for sid in ("S1", "S2"):
        for d in range(1, 60):
            day = (now + timedelta(days=d)).replace(hour=8, minute=0, second=0, microsecond=0)
            db.add(m.Availability(startTime=day, endTime=day.replace(hour=17),
                                  status="available", specialistId=sid))
    db.commit()

    # ---------- نسخه‌ی منتشرشده‌ی آماده برای تست ----------
    db.add(m.DocumentVersion(versionId="V-DEMO1", versionNumber=1, status="published",
                             versionType="original", documentId="D1", createdBy="u_auth"))
    db.commit()
    db.add_all([
        m.Approval(approvalId="A-DEMO1", decision="approved",
                   versionId="V-DEMO1", approvedBy="u_rev"),
        m.Approval(approvalId="A-DEMO2", decision="approved",
                   versionId="V-DEMO1", approvedBy="u_rev2"),
        # بخش ۴ این نسخه رو یه شریک نوشته
        m.PartnerContribution(partnerId="PARTNER-1", sectionReference="Section 4",
                              versionId="V-DEMO1"),
        # صاحب سند اجازه داده پروژه‌ی P3 ازش استفاده کنه
        m.ReusePermission(permissionId="RP1", approvedScope="whole", validUntil=year,
                          status="active", versionId="V-DEMO1", projectId="P3",
                          grantedBy="u_steward")])
    db.commit()

    # ---------- بازرسی نمونه ----------
    # مهندس u_eng یه حساب متخصص هم داره تا گواهی‌هاش از HR خونده بشه
    db.add(m.Specialist(specialistId="S3", skills="inspection", userId="u_eng"))
    db.add(m.Inspection(inspectionId="I1", siteId="SITE-1",
                        inspectionTime=now + timedelta(days=1), syncStatus="synced",
                        projectId="P1"))
    db.commit()
    db.add_all([
        m.Certification(certificationType="Pressure Inspection",
                        validFrom=date(2025, 1, 1), expiryDate=date(2027, 3, 31),
                        specialistId="S3"),
        # مأموریت مهندس: ۱۰ روز آینده معتبره
        m.AssignmentAuthorisation(authorisationId="AU1", siteId="SITE-1",
                                  permittedWork="Pressure test inspection",
                                  validFrom=now - timedelta(days=30),
                                  validUntil=now + timedelta(days=10),
                                  status="active", projectId="P1",
                                  assignedEngineer="u_eng", authorisedBy="u_pm"),
        # نسخه‌ی V-DEMO1 برای سایت SITE-1 تأیید شده
        m.SiteApproval(approvalId="SA-DEMO1", siteId="SITE-1",
                       validFrom=now - timedelta(days=30),
                       validUntil=now + timedelta(days=180), status="active",
                       versionId="V-DEMO1", authorisedBy="u_pm")])
    db.commit()

    db.close()
    print("Seed data added")


if __name__ == "__main__":
    seed()