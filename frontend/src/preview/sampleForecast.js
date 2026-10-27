/**
 * ⚠️ ข้อมูลจำลองเพื่อดูดีไซน์ (UI PREVIEW ONLY)
 *
 * ใช้เฉพาะโหมดตัวอย่าง (?preview=1) เพื่อดูหน้าตาการ์ด/กราฟก่อนโมเดลรายวันจริงมา
 * - ห้ามใช้ในโหมดใช้งานจริงเด็ดขาด — Project.md §19: ค่าพยากรณ์ต้องมาจาก predict() เท่านั้น
 * - ตัวเลขไม่ผูกกับจังหวัด/ขนาดระบบจริงใด ๆ และแบนเนอร์ "โหมดตัวอย่าง" ต้องแสดงคู่หน้าเสมอ
 */

// เส้นโค้งแดดแบบวงรีประกอบเวลา — ใช้สร้างรูปทรงกราฟให้ดูสมจริงเท่านั้น (ไม่ใช่สูตรพยากรณ์)
function daylightKw(hour, peakKw) {
  const sunrise = 6
  const sunset = 18.5
  if (hour <= sunrise || hour >= sunset) return 0
  const phase = Math.PI * ((hour - sunrise) / (sunset - sunrise))
  return Math.round(peakKw * Math.sin(phase) * 100) / 100
}

function buildHourly(dayIso, peakKw) {
  const rows = []
  for (let hour = 0; hour < 24; hour += 1) {
    rows.push({
      time: `${dayIso}T${String(hour).padStart(2, '0')}:00:00+07:00`,
      power_kw: daylightKw(hour, peakKw),
      energy_kwh: daylightKw(hour, peakKw),
    })
  }
  return rows
}

export const SAMPLE_FORECAST = {
  forecast_id: 'sample-preview',
  province: 'กรุงเทพมหานคร (ตัวอย่าง)',
  system_capacity_kwp: 27326,
  model_version: 'sample-preview',
  timezone: 'Asia/Bangkok',
  hourly: [
    ...buildHourly('2026-10-27', 21400),
    ...buildHourly('2026-10-28', 19800),
    ...buildHourly('2026-10-29', 22150),
  ],
  daily: [
    { date: '2026-10-27', energy_kwh: 168400 },
    { date: '2026-10-28', energy_kwh: 155900 },
    { date: '2026-10-29', energy_kwh: 174200 },
  ],
  recommended_hours: [
    { start: '11:00', end: '14:00', reason: 'คาดว่ากำลังผลิตสูง (ตัวอย่าง)' },
  ],
  disclaimer:
    'ข้อมูลในหน้านี้เป็นตัวอย่างจำลองเพื่อดูดีไซน์ — ไม่ใช่ผลพยากรณ์จากโมเดลจริง',
}
