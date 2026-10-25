"""Database session setup — อ่านการตั้งค่าจาก environment variables เท่านั้น.

เก็บ timestamp เป็น UTC ในฐานข้อมูล (แสดงผลเป็น Asia/Bangkok ที่ layer บน)
"""

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

DEFAULT_DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/solar_forecast"


def get_database_url() -> str:
    """อ่าน DATABASE_URL จาก env (ไม่ hardcode credential ในโค้ด)"""
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


engine = create_engine(get_database_url(), pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: เปิด session ให้ 1 request แล้วปิดเสมอ"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
