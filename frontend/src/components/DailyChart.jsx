import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS, TOOLTIP_PROPS, usePrefersReducedMotion } from './chartTheme.js'

/**
 * กราฟแท่งพลังงานรวมรายวัน (kWh) — ใช้ค่าจากโมเดลพยากรณ์รายวันโดยตรง
 * (Project.md §6.4: ค่า kWh มาจากโมเดลรายวัน ไม่ใช่ผลรวมจากกราฟรายชั่วโมง)
 * แท่งสีหมึก มุมเกือบฉาก — สี accent เก็บไว้ให้เส้นรายชั่วโมง (data หลักของหน้า)
 * animate=true เฉพาะผลใหม่จากการกดปุ่ม (แท่งโผล่ตามเส้นรายชั่วโมง)
 * props.data: [{ date: 'YYYY-MM-DD', energy_kwh: number }]
 */
export default function DailyChart({ data = [], animate = false }) {
  const reducedMotion = usePrefersReducedMotion()
  if (!Array.isArray(data) || data.length === 0) {
    return <p className="state-empty">ยังไม่มีข้อมูลพลังงานรายวันจาก API</p>
  }

  const points = data.map((row) => ({
    label: row.date ?? '',
    energyKwh: row.energy_kwh,
  }))

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={280}>
        <BarChart data={points} margin={{ top: 10, right: 12, bottom: 4, left: 0 }}>
          <CartesianGrid stroke={CHART_COLORS.grid} vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={{ stroke: CHART_COLORS.axis }}
          />
          <YAxis
            tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={false}
            width={44}
          />
          <Tooltip
            formatter={(value) => [`${Number(value).toLocaleString('th-TH')} kWh`, 'พลังงานรายวัน']}
            cursor={{ fill: 'rgba(20, 20, 20, 0.04)' }}
            {...TOOLTIP_PROPS}
          />
          <Bar
            dataKey="energyKwh"
            fill={CHART_COLORS.bar}
            radius={[3, 3, 0, 0]}
            maxBarSize={48}
            isAnimationActive={animate && !reducedMotion}
            animationBegin={250}
            animationDuration={600}
            animationEasing="ease-out"
          />
        </BarChart>
      </ResponsiveContainer>
      <p className="meta">
        หมายเหตุ: ค่าพลังงานรายวันมาจากโมเดลพยากรณ์รายวันโดยตรง อาจไม่รวมกับกราฟรายชั่วโมงพอดี
      </p>
    </div>
  )
}
