import { useEffect, useState } from 'react'

/**
 * ธีมกลางของกราฟ (Recharts) — สไตล์ achromatic-ledger: ครอมไร้สี
 * สีเดียว (accent สีแดด) ลงบน data หลักของหน้า = เส้นกำลังผลิตรายชั่วโมง
 * ซีรีส์รอง (แท่งพลังงานรายวัน) เป็นหมึก ตามกฎ "one hue per chart, neutrals for the rest"
 */
export const CHART_COLORS = {
  line: '#c2410c', // accent — เส้นกำลังผลิตรายชั่วโมง (data หลัก)
  bar: '#141414', // หมึก — แท่งพลังงานรายวัน (ซีรีส์รอง)
  grid: '#e5e5e5',
  axis: '#d4d4d4',
  tick: '#6b6b6b',
}

/** true เมื่อผู้ใช้ขอ reduced-motion — ใช้ปิด animation ของ recharts (JS animation ที่ CSS ครอบไม่ถึง) */
export function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(
    () =>
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)')
    const onChange = () => setReduced(media.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  return reduced
}

/** tooltip ลอยได้ (popover) — ขอบ 1px + เงาเบา ๆ ได้ตามกฎ "what floats may shadow" */
export const TOOLTIP_PROPS = {
  contentStyle: {
    borderRadius: 6,
    border: '1px solid #e6e6e6',
    boxShadow: '0 4px 16px -8px rgba(20, 20, 20, 0.24)',
    fontSize: 12,
    background: '#ffffff',
  },
  labelStyle: { color: '#6b6b6b', fontSize: 11, marginBottom: 4 },
  itemStyle: { color: '#141414', fontWeight: 500, padding: 0 },
}
