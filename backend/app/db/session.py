"""Database session setup — อ่านการตั้งค่าจาก environment variables เท่านั้น.

เก็บ timestamp เป็น UTC ในฐานข้อมูล (แสดงผลเป็น Asia/Bangkok ที่ layer บน)
DATABASE_URL ต้องถูกตั้งไว้เสมอ (ดู .env.example) — ไม่มี credential default
"""

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


def get_database_url() -> str:
    """อ่าน DATABASE_URL จาก env — ถ้าไม่ได้ตั้ง ให้ raise อย่างชัดเจน

    ไม่มี credential default (เช่น postgres:postgres@localhost) เพื่อกัน
    การเชื่อมต่อ DB ผิดเงื่อนไขโดยไม่รู้ตัว
    """
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Copy .env.example to .env and configure it "
            "(see Project.md §13 / docker-compose.yml)."
        )
    return url


engine = create_engine(get_database_url(), pool_pre_ping=True)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: เปิด session ให้ 1 request แล้วปิดเสมอ"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
