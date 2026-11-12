import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis } from 'recharts'
import {
  CHART_COLORS,
  TOOLTIP_PROPS,
  usePrefersReducedMotion,
} from './chartTheme.js'

/**
 * กราฟกำลังผลิตรายชั่วโมง (kW) จากผลโมเดล ML รายชั่วโมงเอง
 * สไตล์กราฟเรียวตามรูปอ้างอิง: แท่งผอมขอบมน ไร้แกนตัวเลข/เส้นกริด —
 * ค่าแน่นอนอยู่ที่ tooltip และตัวเลขใหญ่เหนือกราฟ (ในการ์ดเดียวกัน)
 * ป้ายแกนเวลาแสดงวันที่ตอนเปลี่ยนวัน เห็นพรมแดนวันในผลหลายวัน
 * animate=true เฉพาะผลใหม่จากการกดปุ่ม (แท่งไต่ขึ้น 600ms)
 * props.data: [{ time: ISO string, power_kw: number }]
 */
export default function HourlyChart({ data = [], animate = false }) {
  const reducedMotion = usePrefersReducedMotion()
  if (!Array.isArray(data) || data.length === 0) {
    return (
      <p className="state-empty">ยังไม่มีข้อมูลกำลังผลิตรายชั่วโมงจาก API</p>
    )
  }

  // ป้ายแกนเวลา: HH:MM เป็นหลัก แต่จุดเปลี่ยนวัน ใส่วันที่แทน — คนอ่านเห็นพรมแดนวัน
  let lastDate = null
  const points = data.map((row) => {
    const date = typeof row.time === 'string' ? row.time.slice(0, 10) : null
    const time =
      typeof row.time === 'string'
        ? new Date(row.time).toLocaleTimeString('th-TH', {
            hour: '2-digit',
            minute: '2-digit',
            timeZone: 'Asia/Bangkok',
          })
        : ''
    const dayChanged = date !== null && date !== lastDate
    lastDate = date
    return {
      label: dayChanged
        ? new Date(row.time).toLocaleDateString('th-TH', {
            day: 'numeric',
            month: 'short',
            timeZone: 'Asia/Bangkok',
          })
        : time,
      powerKw: row.power_kw,
    }
  })

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={240}>
        <BarChart
          data={points}
          margin={{ top: 8, right: 12, bottom: 4, left: 0 }}
        >
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={false}
            minTickGap={28}
            interval="preserveStartEnd"
          />
          <Tooltip
            formatter={(value) => [
              `${Number(value).toLocaleString('th-TH')} kW`,
              'กำลังผลิต',
            ]}
            cursor={{ fill: 'rgba(64, 54, 24, 0.05)' }}
            {...TOOLTIP_PROPS}
          />
          <Bar
            dataKey="powerKw"
            fill={CHART_COLORS.line}
            radius={[2, 2, 0, 0]}
            maxBarSize={5}
            isAnimationActive={animate && !reducedMotion}
            animationDuration={600}
            animationEasing="ease-out"
          />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
