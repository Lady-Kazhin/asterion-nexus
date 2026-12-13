from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import Base, engine
import models
from seed import seed
from components.integration.router import router as integration_router
from components.access.router import router as access_router
from components.booking.router import router as booking_router
from components.document.router import router as document_router
from components.inspection.router import router as inspection_router

# جدول‌ها رو می‌سازه
Base.metadata.create_all(bind=engine)

# اگه دیتابیس خالی باشه، داده‌ی نمونه رو می‌سازه
# (سرور آنلاین با دیتابیس خالی شروع می‌کنه)
seed()

app = FastAPI(title="Asterion Nexus")

# اجازه می‌ده صفحه‌ی React با این سرور حرف بزنه
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

app.include_router(integration_router)
app.include_router(access_router)
app.include_router(booking_router)
app.include_router(document_router)
app.include_router(inspection_router)


@app.get("/")
def home():
    return {"message": "Nexus is running"}