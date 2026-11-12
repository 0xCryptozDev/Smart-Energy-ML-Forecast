import { useEffect, useRef, useState } from 'react'

/**
 * นับตัวเลขขึ้นถึงค่าเป้าหมาย — ฟีดแบ็กของ "ผลพยากรณ์มาถึง" (focal moment เดียวของระบบ)
 * ทำงานเฉพาะเมื่อ animate=true เท่านั้น; reduced-motion → ตั้งค่าสุดท้ายทันที
 * หน้าที่ใช้ต้องเผื่อค่าจริงไว้ทาง aria (จอผู้อ่านไม่ควรอ่านเลขระหว่างนับ)
 */
export function useCountUp(target, animate, { duration = 700 } = {}) {
  const [display, setDisplay] = useState(target)
  const rafRef = useRef(0)

  useEffect(() => {
    const reduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (!animate || reduced || !Number.isFinite(target)) {
      cancelAnimationFrame(rafRef.current)
      setDisplay(target)
      return
    }
    const from = 0
    const start = performance.now()
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - t, 3) // cubic out — มาถึงแบบมั่นใจ ไม่เด้ง
      setDisplay(from + (target - from) * eased)
      if (t < 1) rafRef.current = requestAnimationFrame(tick)
    }
    rafRef.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(rafRef.current)
  }, [target, animate, duration])

  return display
}
