"""Database session setup — อ่านการตั้งค่าจาก environment variables เท่านั้น.

เก็บ timestamp เป็น UTC ในฐานข้อมูล (แสดงผลเป็น Asia/Bangkok ที่ layer บน)
DATABASE_URL ต้องถูกตั้งไว้เสมอ (ดู .env.example) — ไม่มี credential default

engine สร้างแบบ **lazy**: import module นี้จะไม่ connect ทันที (จำเป็นสำหรับ
import app ในเทสต์/เครื่องที่ยังไม่ตั้ง DATABASE_URL) — engine จะถูกสร้าง
ครั้งแรกที่เรียก get_engine() (เช่นตอน startup หรือ request แรกที่ใช้ DB)
"""

import os
from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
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


# สถานะ global ของ engine (สร้างครั้งเดียวเมื่อเรียก get_engine() ครั้งแรก)
_engine: Engine | None = None
_session_factory: sessionmaker | None = None


def get_engine() -> Engine:
    """คืน SQLAlchemy engine แบบ lazy — create_engine ครั้งแรกที่เรียก"""
    global _engine, _session_factory
    if _engine is None:
        _engine = create_engine(get_database_url(), pool_pre_ping=True)
        _session_factory = sessionmaker(
            bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
    return _engine


def get_session_factory() -> sessionmaker:
    """คืน sessionmaker ที่ bind กับ lazy engine (สร้าง engine ก่อนถ้ายังไม่มี)"""
    get_engine()
    assert _session_factory is not None  # get_engine() ตั้งค่าไว้แล้วเสมอ
    return _session_factory


def reset_engine() -> None:
    """ล้าง engine/factory ที่สร้างไว้ (ใช้ในเทสต์เพื่อเปลี่ยน DATABASE_URL)"""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: เปิด session ให้ 1 request แล้วปิดเสมอ"""
    db: Any = get_session_factory()()
    try:
        yield db
    finally:
        db.close()
