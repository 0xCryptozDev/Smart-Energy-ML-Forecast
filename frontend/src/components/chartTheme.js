import { useEffect, useState } from 'react'

/**
 * ธีมกลางของกราฟ (Recharts) — ต้นแบบ before: หมึกเข้ม + สีแดดบน data หลัก
 * สีทั้งหมด "อ่านจาก design tokens ใน index.css" ผ่าน CSS custom properties
 * ทุกครั้งที่ถูกเข้าถึง — แก้ token ที่เดียวกราฟตามทันที ไม่มีสำเนาค่าแล้วหลุด sync
 */
function token(name, fallback) {
  if (typeof window === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

export const CHART_COLORS = {
  /** accent — เส้นกำลังผลิตรายชั่วโมง (data หลักของหน้า) */
  get line() {
    return token('--accent', '#ea580c')
  },
  /** หมึก — แท่งพลังงานรายวัน (ซีรีส์รอง) */
  get bar() {
    return token('--text', '#0f172a')
  },
  get grid() {
    return token('--grid', '#e2e8f0')
  },
  get axis() {
    return token('--control', '#cbd5e1')
  },
  get tick() {
    return token('--muted', '#475569')
  },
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
  get contentStyle() {
    return {
      borderRadius: 8,
      border: `1px solid ${token('--border', '#e2e8f0')}`,
      boxShadow: '0 4px 16px -8px rgba(15, 23, 42, 0.24)',
      fontSize: 12,
      background: token('--surface', '#ffffff'),
    }
  },
  get labelStyle() {
    return { color: token('--muted', '#475569'), fontSize: 11, marginBottom: 4 }
  },
  get itemStyle() {
    return { color: token('--text', '#0f172a'), fontWeight: 500, padding: 0 }
  },
}
