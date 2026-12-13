import uuid
from datetime import datetime, timedelta, time
from sqlalchemy.orm import Session
from components.booking.interface import IBookingService
from components.access.interface import IAccessService
from components.integration.interface import IIntegrationService
from models import Specialist, Availability, Booking, UserAccount


class BookingService(IBookingService):

    # دو فلش خط‌چین دیاگرام: Booking از Access و Integration استفاده می‌کنه
    def __init__(self, db: Session, access: IAccessService,
                 integration: IIntegrationService):
        self.db = db
        self.access = access
        self.integration = integration

    # ---------------- چک‌های کوچک ----------------
    def _has_skills(self, specialist, requiredSkills: str) -> bool:
        required = [s.strip().lower() for s in requiredSkills.split(",") if s.strip()]
        have = [s.strip().lower() for s in specialist.skills.split(",")]
        return all(r in have for r in required)

    def _certification_valid(self, specialistId: str, start: datetime, end: datetime) -> bool:
        # گواهی باید از اول تا آخر بازه معتبر باشه، نه فقط امروز
        for c in self.integration.getCertifications(specialistId):
            if c["validFrom"] <= start.date() and c["expiryDate"] >= end.date():
                return True
        return False

    def _is_available(self, specialistId: str, start: datetime, end: datetime) -> bool:
        day = start.date()
        while day <= end.date():
            day_start = datetime.combine(day, time.min)
            windows = (self.db.query(Availability)
                       .filter(Availability.specialistId == specialistId,
                               Availability.status == "available",
                               Availability.startTime >= day_start,
                               Availability.startTime < day_start + timedelta(days=1))
                       .all())
            if not windows:
                return False
            if start.date() == end.date():
                # رزرو توی یک روز: باید کامل توی یک بازه‌ی کاری جا بشه
                if not any(w.startTime <= start and end <= w.endTime for w in windows):
                    return False
            elif day == start.date():
                if not any(w.startTime <= start <= w.endTime for w in windows):
                    return False
            elif day == end.date():
                if not any(w.startTime <= end <= w.endTime for w in windows):
                    return False
            day += timedelta(days=1)
        return True

    def _has_overlap(self, specialistId: str, start: datetime, end: datetime) -> bool:
        # فقط رزروهای تأییدشده حساب می‌شن. رزرو پشت‌سرهم (پایان = شروع بعدی) مشکلی نداره
        return (self.db.query(Booking)
                .filter(Booking.specialistId == specialistId,
                        Booking.status == "confirmed",
                        Booking.startTime < end,
                        Booking.endTime > start)
                .first() is not None)

    def _naive(self, d: datetime) -> datetime:
        return d.replace(tzinfo=None)

    def _reply(self, result: str, reason: str, bookingId=None) -> dict:
        return {"result": result, "reason": reason, "bookingId": bookingId}

    # ---------------- UC3: پیدا کردن متخصص ----------------
    def findSpecialists(self, userId, projectId, requiredSkills, start, end) -> dict:
        start, end = self._naive(start), self._naive(end)
        if end <= start:
            return {"result": "rejected", "reason": "End time must be after start time",
                    "specialists": []}

        access = self.access.checkAccess(userId, projectId, "read")
        if access["decision"] != "granted":
            return {"result": access["decision"], "reason": access["reason"],
                    "specialists": []}

        found = []
        for sp in self.db.query(Specialist).all():
            if not self._has_skills(sp, requiredSkills):
                continue
            # گواهی منقضی یا در حال انقضا وسط کار: اصلاً نشون داده نمی‌شه
            if not self._certification_valid(sp.specialistId, start, end):
                continue
            free = (self._is_available(sp.specialistId, start, end)
                    and not self._has_overlap(sp.specialistId, start, end))
            user = self.db.get(UserAccount, sp.userId)
            found.append({"specialistId": sp.specialistId,
                          "name": user.name if user else sp.specialistId,
                          "skills": sp.skills,
                          # بدون هیچ جزئیات پروژه یا کلاینت (محرمانگی)
                          "status": "Eligible" if free else "Unavailable"})
        return {"result": "ok", "specialists": found}

    # ---------------- UC4: رزرو ----------------
    def bookSpecialist(self, userId, specialistId, projectId, start, end,
                       requiredSkills="") -> dict:
        start, end = self._naive(start), self._naive(end)
        if end <= start:
            return self._reply("rejected", "End time must be after start time")

        # ۱) مجوز مدیر
        access = self.access.checkAccess(userId, projectId, "write")
        if access["decision"] == "pending":
            return self._reply("pending", access["reason"])
        if access["decision"] != "granted":
            return self._reply("rejected", "No permission to book: " + access["reason"])

        specialist = self.db.get(Specialist, specialistId)
        if not specialist:
            return self._reply("rejected", "Specialist not found")

        # ۲) مهارت
        if not self._has_skills(specialist, requiredSkills):
            return self._reply("rejected", "Specialist does not have the required skills")

        # ۳) گواهی برای کل بازه
        if not self._certification_valid(specialistId, start, end):
            return self._reply("rejected",
                               "Certification is not valid for the full booking period")

        # ۴) تأیید کلاینت
        approval = self.integration.verifyClientApproval(specialistId, projectId, start, end)
        if not approval["approved"]:
            return self._reply("rejected", "Client approval is missing for this specialist")

        # ۵) در دسترس بودن
        if not self._is_available(specialistId, start, end):
            return self._reply("rejected", "Specialist is not available in this period")

        # ۶) آخرین چک درست قبل از ذخیره: رزرو هم‌پوشان تأییدشده
        if self._has_overlap(specialistId, start, end):
            return self._reply("rejected",
                               "Specialist is already booked (an earlier confirmed booking stands)")

        booking = Booking(bookingId="B-" + uuid.uuid4().hex[:8],
                          startTime=start, endTime=end, status="confirmed",
                          specialistId=specialistId, projectId=projectId,
                          requestedBy=userId, clientApprovalId=approval["approvalId"])
        self.db.add(booking)
        self.db.commit()
        return self._reply("confirmed", "Booking confirmed", booking.bookingId)