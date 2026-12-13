from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# آدرس دیتابیس: یه فایل کنار کدها
engine = create_engine("sqlite:///nexus.db",
                       connect_args={"check_same_thread": False})

# هر درخواست API یه «جلسه» با دیتابیس باز می‌کنه
SessionLocal = sessionmaker(bind=engine, autoflush=False)

# همه‌ی مدل‌ها از این کلاس ارث می‌برن
class Base(DeclarativeBase):
    pass

# تابعی که بعداً API ازش استفاده می‌کنه
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()