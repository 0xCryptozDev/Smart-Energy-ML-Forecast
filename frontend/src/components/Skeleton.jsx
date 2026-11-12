/**
 * แท่งเทาสำหรับสถานะกำลังโหลด (app-screens §11) — ขนาดตามของจริง ไม่มี shimmer
 * ไม่มีการเลื่อน layout เมื่อข้อมูลมาจริง; ครอบด้วย role="status" + ข้อความ sr-only ที่หน้าใช้
 */
export function Skeleton({ w = '100%', h = 14, style }) {
  return (
    <span className="skel" aria-hidden="true" style={{ width: w, height: h, ...style }} />
  )
}
