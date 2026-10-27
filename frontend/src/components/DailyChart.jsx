import {
  Bar,
  BarChart,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
} from 'recharts'
import {
  CHART_COLORS,
  TOOLTIP_PROPS,
  usePrefersReducedMotion,
} from './chartTheme.js'

/**
 * กราฟแท่งพลังงานรวมรายวัน (kWh) — ใช้ค่าจากโมเดลพยากรณ์รายวันโดยตรง
 * (Project.md §6.4: ค่า kWh มาจากโมเดลรายวัน ไม่ใช่ผลรวมจากกราฟรายชั่วโมง)
 * ไร้แกนตัวเลข/เส้นกริด ตามรูปอ้างอิง — ค่าแน่นอนอยู่ที่ tooltip และช่องค่าเหนือกราฟ
 * แท่ง "วันแรกของช่วง" สี accent พร้อมป้ายบนแท่งโดยตรง · วันถัดไปเทาอุ่นพื้นหลัง
 * animate=true เฉพาะผลใหม่จากการกดปุ่ม (แท่งโผล่ตามเส้นรายชั่วโมง)
 * props.data: [{ date: 'YYYY-MM-DD', energy_kwh: number }]
 */

/** ป้ายบนแท่งโดยตรง — เฉพาะแท่งแรก (identity ไม่พึ่งสีลอย ๆ) */
function todayLabel({ x, y, width, index }, ink) {
  if (index !== 0) return null
  return (
    <text
      x={x + width / 2}
      y={y - 8}
      textAnchor="middle"
      fontSize={11}
      fontWeight={600}
      fill={ink}
    >
      วันแรกของช่วง
    </text>
  )
}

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
        <BarChart
          data={points}
          margin={{ top: 20, right: 12, bottom: 4, left: 0 }}
        >
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            formatter={(value) => [
              `${Number(value).toLocaleString('th-TH')} kWh`,
              'พลังงานรายวัน',
            ]}
            cursor={{ fill: 'rgba(64, 54, 24, 0.05)' }}
            {...TOOLTIP_PROPS}
          />
          <Bar
            dataKey="energyKwh"
            radius={[4, 4, 0, 0]}
            maxBarSize={48}
            isAnimationActive={animate && !reducedMotion}
            animationBegin={250}
            animationDuration={600}
            animationEasing="ease-out"
          >
            <LabelList
              dataKey="energyKwh"
              content={(props) => todayLabel(props, CHART_COLORS.accentInk)}
            />
            {points.map((entry, index) => (
              <Cell
                key={entry.label ?? index}
                fill={index === 0 ? CHART_COLORS.barToday : CHART_COLORS.bar}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <p className="meta">
        หมายเหตุ: ค่าพลังงานรายวันมาจากโมเดลพยากรณ์รายวันโดยตรง
        อาจไม่รวมกับกราฟรายชั่วโมงพอดี
      </p>
    </div>
  )
}
