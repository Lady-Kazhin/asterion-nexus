from abc import ABC, abstractmethod
from datetime import datetime


class IBookingService(ABC):
    """قرارداد کامپوننت Specialist Booking (IBookingService توی دیاگرام)"""

    @abstractmethod
    def findSpecialists(self, userId: str, projectId: str, requiredSkills: str,
                        start: datetime, end: datetime) -> dict:
        """UC3: متخصص‌های مناسب برای یک بازه"""

    @abstractmethod
    def bookSpecialist(self, userId: str, specialistId: str, projectId: str,
                       start: datetime, end: datetime,
                       requiredSkills: str = "") -> dict:
        """UC4: رزرو متخصص (confirmed / rejected / pending)"""