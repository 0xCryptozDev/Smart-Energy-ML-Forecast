import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS, TOOLTIP_PROPS, usePrefersReducedMotion } from './chartTheme.js'

/**
 * กราฟกำลังผลิตรายชั่วโมง (kW) จากผลโมเดล ML รายชั่วโมงเอง
 * เส้น 2px ชิ้นตรง (ไม่ดัดโค้ง — ไม่แต่งค่าระหว่างชั่วโมง) พื้นที่โปร่งจางเบา ๆ
 * animate=true เฉพาะเมื่อผลใหม่มาจากการกดปุ่ม (focal: เส้นวาดตัวเอง 700ms)
 * props.data: [{ time: ISO string, power_kw: number }]
 */
export default function HourlyChart({ data = [], animate = false }) {
  const reducedMotion = usePrefersReducedMotion()
  if (!Array.isArray(data) || data.length === 0) {
    return <p className="state-empty">ยังไม่มีข้อมูลกำลังผลิตรายชั่วโมงจาก API</p>
  }

  // ป้ายแกนเวลา: HH:MM เป็นหลัก แต่จุดเปลี่ยนวัน ใส่วันที่แทน — คนอ่านเห็นพรมแดนวันในผลหลายวัน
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

  // จุด peak ของซีรีส์ — หมุดบนกราฟคือหลักฐานของตัวเลข "กำลังผลิตสูงสุด" ที่การ์ดข้าง ๆ พูดถึง
  const peak = points.reduce(
    (best, p) => (!best || p.powerKw > best.powerKw ? p : best),
    null,
  )

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={280}>
        <AreaChart data={points} margin={{ top: 10, right: 12, bottom: 4, left: 0 }}>
          <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={{ stroke: CHART_COLORS.axis }}
            minTickGap={28}
            interval="preserveStartEnd"
          />
          <YAxis
            tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={false}
            width={44}
          />
          <Tooltip
            formatter={(value) => [`${Number(value).toLocaleString('th-TH')} kW`, 'กำลังผลิต']}
            cursor={{ stroke: CHART_COLORS.axis, strokeDasharray: '3 3' }}
            {...TOOLTIP_PROPS}
          />
          <Area
            type="linear"
            dataKey="powerKw"
            stroke={CHART_COLORS.line}
            strokeWidth={2}
            fill={CHART_COLORS.line}
            fillOpacity={0.07}
            dot={false}
            activeDot={{ r: 3.5, strokeWidth: 2, stroke: '#fff' }}
            isAnimationActive={animate && !reducedMotion}
            animationDuration={700}
            animationEasing="ease-out"
          />
          {peak &&
            points.filter((p) => p.label === peak.label).length === 1 && (
              <ReferenceDot
                x={peak.label}
                y={peak.powerKw}
                r={4}
                fill={CHART_COLORS.line}
                stroke="#fff"
                strokeWidth={1.5}
              />
            )}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}
