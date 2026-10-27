/**
 * ตัวช่วย semantic ของ recommended_hours (ผล cryptoz-review ฝั่ง frontend)
 * - start/end ต้องเป็น "HH:MM" เลข 2 หลักเสมอ — ช่วงแนะนำไม่ข้ามวัน (start < end)
 * - end อาจเป็น "24:00" = สิ้นวัน (นาทีที่ 1440) ตามหมายเหตุใน docs/api.md
 *   ห้าม parse ตรง ๆ เป็นชั่วโมงเพราะจะได้ค่าเกิน/ลบและเรียงลำดับผิด
 */

const HHMM_2DIGIT = /^([01]\d|2[0-4]):([0-5]\d)$/

/**
 * แปลง "HH:MM" เป็นจำนวนนาทีจากเที่ยงคืน
 * คืน null หากรูปแบบไม่ใช่เลข 2 หลัก หรือ (เมื่อไม่อนุญาต) เป็น 24:00
 */
export function parseHhMmMinutes(value, { allowEndOfDay = false } = {}) {
  if (typeof value !== 'string') return null
  const match = HHMM_2DIGIT.exec(value)
  if (!match) return null
  const minutes = Number(match[1]) * 60 + Number(match[2])
  if (minutes === 1440 && !allowEndOfDay) return null // "24:00" ใช้เป็น start ไม่ได้
  return minutes
}

/**
 * กรองช่วงเวลาที่ผิด semantic ออก (format ไม่ตรง / ข้ามวัน / start >= end)
 * แล้วเรียงใหม่ตามเวลาเริ่ม รองรับ end = "24:00" ถูกต้อง
 */
export function normalizeRecommendations(recommendations) {
  if (!Array.isArray(recommendations)) return []
  return recommendations
    .map((item) => ({
      item,
      startMinutes: parseHhMmMinutes(item?.start),
      endMinutes: parseHhMmMinutes(item?.end, { allowEndOfDay: true }),
    }))
    .filter(
      ({ startMinutes, endMinutes }) =>
        startMinutes !== null && endMinutes !== null && endMinutes > startMinutes,
    )
    .sort((a, b) => a.startMinutes - b.startMinutes || a.endMinutes - b.endMinutes)
    .map(({ item }) => item)
}
