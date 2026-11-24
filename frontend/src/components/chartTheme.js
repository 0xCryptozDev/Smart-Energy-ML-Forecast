import { useEffect, useState } from 'react'

/**
 * ธีมกลางของกราฟ (Recharts) — ลานแดดยามเช้า: หมึกอุ่น + ส้มบน data หลักเท่านั้น
 * สีทั้งหมด "อ่านจาก design tokens ใน index.css" ผ่าน CSS custom properties
 * ทุกครั้งที่ถูกเข้าถึง — แก้ token ที่เดียวกราฟตามทันที ไม่มีสำเนาค่าแล้วหลุด sync
 */
function token(name, fallback) {
  if (typeof window === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim()
  return value || fallback
}

export const CHART_COLORS = {
  /** accent — เส้นกำลังผลิตรายชั่วโมง + แท่ง "วันแรก" ของกราฟรายวัน (data หลัก) */
  get line() {
    return token('--accent', '#ea580c')
  },
  get barToday() {
    return token('--accent', '#ea580c')
  },
  /** ส้มเข้มสำหรับป้ายตัวอักษรเล็กบนกราฟ — ≥4.5:1 */
  get accentInk() {
    return token('--accent-ink', '#c2410c')
  },
  /** แท่งเทียบวันถัดไป — เทาอุ่น อ่านค่าจาก y-axis/tooltip เป็นหลัก */
  get bar() {
    return token('--bar-neutral', '#cfc9b4')
  },
  get tick() {
    return token('--muted', '#5f5c51')
  },
  get positive() {
    return token('--positive', '#2e7d32')
  },
}

/** true เมื่อผู้ใช้ขอ reduced-motion — ปิด animation ของ recharts (JS animation ที่ CSS ครอบไม่ถึง) */
export function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(
    () =>
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)')
    const onChange = () => setReduced(media.matches)
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  return reduced
}

/** tooltip ลอยได้ (popover) — ขอบ 1px + เงาเบา ๆ ตามกฎ "what floats may shadow" */
export const TOOLTIP_PROPS = {
  get contentStyle() {
    return {
      borderRadius: 10,
      border: `1px solid ${token('--border', '#e6e2d3')}`,
      boxShadow: '0 8px 24px -12px rgba(64, 54, 24, 0.35)',
      fontSize: 12,
      background: token('--surface', '#ffffff'),
    }
  },
  get labelStyle() {
    return {
      color: token('--muted', '#5f5c51'),
      fontSize: 11,
      marginBottom: 4,
    }
  },
  get itemStyle() {
    return { color: token('--text', '#23201a'), fontWeight: 500, padding: 0 }
  },
}
