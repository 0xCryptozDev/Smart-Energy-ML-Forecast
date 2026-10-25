"""Recommendation service — แนะนำช่วงเวลาใช้ไฟ (FR-07).

ข้อบังคับ (Project.md §19 rule 6):
- จัดอันดับจาก **ผลพยากรณ์รายชั่วโมงจาก ML เท่านั้น** (ค่า power_kw ที่โมเดล predict มา)
- **ห้าม** สร้าง/คำนวณค่ากำลังผลิตขึ้นเองในไฟล์นี้ — ถ้าไม่มีผลพยากรณ์
  ให้คืนลิสต์ว่าง ไม่มีการสมมติค่าใด ๆ
- คำแนะนำเป็นแนวทางวางแผน ไม่ใช่การรับประกันว่าค่าไฟจะลดลงจริง
"""

from typing import Any

# จำนวนชั่วโมงสูงสุดต่อ 1 ช่วงแนะนำ (§7: 2-4 ชั่วโมงต่อช่วง หรือช่วงต่อเนื่องที่เหมาะสม)
DEFAULT_TOP_HOURS = 4


def recommend_hours(
    hourly_predictions: list[dict[str, Any]],
    top_hours: int = DEFAULT_TOP_HOURS,
    min_consecutive: int = 2,
) -> list[dict[str, str]]:
    """จัดอันดับชั่วโมงที่คาดว่าผลิตได้สูง จากผลพยากรณ์รายชั่วโมงที่มีอยู่แล้ว

    Args:
        hourly_predictions: ลิสต์ผลพยากรณ์รายชั่วโมง รูปแบบ
            [{"time": "2026-10-24T11:00:00+07:00", "power_kw": 3.1}, ...]
            (ค่า power_kw ต้องมาจาก model.predict() เท่านั้น)
        top_hours: จำนวนชั่วโมงที่จะเสนอ (ตัดให้ไม่เกินจำนวนที่มีจริง)
        min_consecutive: ความยาวขั้นต่ำของช่วงต่อเนื่องที่จะจัดเป็นช่วงแนะนำ

    Returns:
        ลิสต์ช่วงแนะนำ [{"start": "11:00", "end": "14:00", "reason": "..."}]
        คืนลิสต์ว่างถ้าไม่มีผลพยากรณ์ — **ไม่สร้างค่ากำลังผลิตขึ้นเอง**
    """
    if not hourly_predictions:
        # ไม่มี forecast run → ไม่มีคำแนะนำ (ห้าม invent ค่า)
        return []

    # เรียงจากมากไปน้อยตามค่า power_kw ที่โมเดลให้มา (การเรียงลำดับผลทำนาย = อนุญาต)
    ranked = sorted(hourly_predictions, key=lambda p: p["power_kw"], reverse=True)
    selected = ranked[: max(0, min(top_hours, len(ranked)))]

    # เรียงตามเวลากลับ แล้วจับกลุ่มชั่วโมงติดกันเป็นช่วงเวลา (ใช้เฉพาะข้อมูลเวลา/ค่าที่มีอยู่)
    selected.sort(key=lambda p: p["time"])
    windows = _group_consecutive(selected, min_consecutive)

    return [
        {
            "start": window["start"],
            "end": window["end"],
            "reason": "คาดว่ากำลังผลิตสูงในช่วงนี้ (จัดอันดับจากผลพยากรณ์ของโมเดล ML)",
        }
        for window in windows
    ]


def _group_consecutive(
    selected: list[dict[str, Any]], min_consecutive: int
) -> list[dict[str, str]]:
    """จัดกลุ่มชั่วโมงที่ติดกัน (ต่างกัน 1 ชั่วโมง) เป็นช่วง HH:MM-HH:MM

    ใช้เฉพาะค่า time/power_kw ที่ได้จากผลพยากรณ์ ไม่คำนวณค่าผลิตใหม่
    ช่วงที่ข้ามเที่ยงคืนจะถูก **แบ่งเป็น 2 ช่วง** (start/end เป็น HH:MM ของวันเดียวกัน
    ไม่งั้นจะได้ "23:00"–"01:00" ที่ดูกลับด้าน)
    """
    from datetime import datetime, timedelta

    windows: list[dict[str, str]] = []
    current: list[dict[str, Any]] = []

    def flush() -> None:
        if len(current) >= min_consecutive:
            start_dt = datetime.fromisoformat(current[0]["time"])
            last_dt = datetime.fromisoformat(current[-1]["time"])
            end_dt = last_dt + timedelta(hours=1)
            # end เป็น exclusive end — ถ้า +1 ชม. ข้ามเที่ยงคืน ใช้ "24:00" (ISO 8601)
            # แทน "00:00" เพื่อไม่ให้ end ดูเล็กกว่า start
            end = "24:00" if end_dt.date() != last_dt.date() else end_dt.strftime("%H:%M")
            windows.append(
                {
                    "start": start_dt.strftime("%H:%M"),
                    "end": end,
                }
            )
        current.clear()

    for pred in selected:
        if current:
            prev_dt = datetime.fromisoformat(current[-1]["time"])
            curr_dt = datetime.fromisoformat(pred["time"])
            # ต่างเวลาไม่ใช่ 1 ชั่วโมง หรือข้ามวันใหม่ → เริ่มช่วงใหม่ (กัน window ข้ามเที่ยงคืน)
            if curr_dt - prev_dt != timedelta(hours=1) or curr_dt.date() != prev_dt.date():
                flush()
        current.append(pred)
    flush()
    return windows
