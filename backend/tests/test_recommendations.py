"""Unit tests ของ recommendations (C4) — จัดอันดับผล ML เท่านั้น ห้าม invent ค่า"""

from app.services.recommendations import recommend_hours


def test_recommend_hours_groups_consecutive_hours() -> None:
    """ชั่วโมงค่าสูงที่ติดกัน → รวมเป็นช่วงเดียว HH:MM-HH:MM"""
    preds = [
        {"time": "2026-10-25T09:00:00+07:00", "power_kw": 1.0},
        {"time": "2026-10-25T10:00:00+07:00", "power_kw": 3.0},
        {"time": "2026-10-25T11:00:00+07:00", "power_kw": 3.5},
        {"time": "2026-10-25T12:00:00+07:00", "power_kw": 3.2},
        {"time": "2026-10-25T13:00:00+07:00", "power_kw": 0.5},
    ]
    result = recommend_hours(preds, top_hours=3)  # 10, 11, 12 (ติดกัน)
    assert result == [
        {"start": "10:00", "end": "13:00", "reason": result[0]["reason"]}
    ]
    assert "ML" in result[0]["reason"]


def test_recommend_hours_splits_non_consecutive_hours() -> None:
    """ชั่วโมงสูงที่ไม่ติดกัน → แยกเป็นหลายช่วง (ช่วงสั้นกว่า min_consecutive ถูกตัด)"""
    preds = [
        {"time": "2026-10-25T08:00:00+07:00", "power_kw": 3.0},
        {"time": "2026-10-25T09:00:00+07:00", "power_kw": 2.9},
        {"time": "2026-10-25T10:00:00+07:00", "power_kw": 0.2},
        {"time": "2026-10-25T11:00:00+07:00", "power_kw": 0.1},
        {"time": "2026-10-25T12:00:00+07:00", "power_kw": 2.8},
        {"time": "2026-10-25T13:00:00+07:00", "power_kw": 2.7},
    ]
    result = recommend_hours(preds, top_hours=4)  # 08, 09, 12, 13
    assert [w["start"] for w in result] == ["08:00", "12:00"]
    assert [w["end"] for w in result] == ["10:00", "14:00"]


def test_recommend_hours_empty_predictions_returns_empty_list() -> None:
    """ไม่มีผลพยากรณ์ → คืนลิสต์ว่าง ไม่สมมติค่าใด ๆ"""
    assert recommend_hours([]) == []


def test_recommend_hours_top_hours_capped_by_available_rows() -> None:
    preds = [{"time": f"2026-10-25T0{h}:00:00+07:00", "power_kw": float(h)} for h in range(1, 4)]
    result = recommend_hours(preds, top_hours=10)
    assert len(result) == 1  # ทั้ง 3 ชั่วโมงติดกัน
    assert result[0]["start"] == "01:00" and result[0]["end"] == "04:00"


def test_recommend_hours_split_at_midnight_no_inverted_range() -> None:
    """ช่วงข้ามเที่ยงคืนต้องแบ่ง 2 ช่วง — end ที่จบ 23:00 แสดงเป็น '24:00' ไม่ใช่ '00:00'"""
    preds = [
        {"time": "2026-10-25T22:00:00+07:00", "power_kw": 3.0},
        {"time": "2026-10-25T23:00:00+07:00", "power_kw": 2.9},
        {"time": "2026-10-26T00:00:00+07:00", "power_kw": 2.8},
        {"time": "2026-10-26T01:00:00+07:00", "power_kw": 2.7},
    ]
    result = recommend_hours(preds, top_hours=4)
    assert result == [
        {"start": "22:00", "end": "24:00", "reason": result[0]["reason"]},
        {"start": "00:00", "end": "02:00", "reason": result[1]["reason"]},
    ]
