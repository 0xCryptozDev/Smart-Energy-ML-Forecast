import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS, TOOLTIP_PROPS } from './chartTheme.js'

/**
 * ภาพรวมรูปทรงการผลิตเฉลี่ยรายชั่วโมงจากผล forecast ทั้งช่วง
 * เป็นการสรุปเพื่อ visualization เท่านั้น ไม่สร้างค่าพยากรณ์ใหม่หรือใช้แทนโมเดล
 */
export default function AverageDayProfile({ data = [] }) {
  const buckets = Array.from({ length: 24 }, (_, hour) => ({ hour, values: [] }))
  data.forEach((row) => {
    if (typeof row?.time !== 'string' || !Number.isFinite(row?.power_kw)) return
    const hour = Number(
      new Intl.DateTimeFormat('en-GB', {
        hour: '2-digit',
        hourCycle: 'h23',
        timeZone: 'Asia/Bangkok',
      }).format(new Date(row.time)),
    )
    if (Number.isInteger(hour) && buckets[hour]) buckets[hour].values.push(row.power_kw)
  })

  const points = buckets.map(({ hour, values }) => ({
    hour: `${String(hour).padStart(2, '0')}:00`,
    averageKw:
      values.length > 0
        ? values.reduce((total, value) => total + value, 0) / values.length
        : null,
  }))
  const valid = points.filter((point) => Number.isFinite(point.averageKw))
  if (valid.length === 0) {
    return <p className="state-empty">ยังไม่มีข้อมูลเพียงพอสำหรับโปรไฟล์รายวัน</p>
  }
  const peak = valid.reduce((best, point) =>
    point.averageKw > best.averageKw ? point : best,
  )

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={270}>
        <AreaChart data={points} margin={{ top: 12, right: 12, bottom: 4, left: -8 }}>
          <defs>
            <linearGradient id="solarProfileFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={CHART_COLORS.line} stopOpacity={0.34} />
              <stop offset="100%" stopColor={CHART_COLORS.line} stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="var(--grid)" strokeDasharray="3 5" vertical={false} />
          <XAxis
            dataKey="hour"
            tick={{ fontSize: 12, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={false}
            interval={2}
          />
          <YAxis
            tick={{ fontSize: 12, fill: CHART_COLORS.tick }}
            tickLine={false}
            axisLine={false}
            width={46}
            unit=" kW"
          />
          <Tooltip
            formatter={(value) => [
              `${Number(value).toLocaleString('th-TH', { maximumFractionDigits: 2 })} kW`,
              'ค่าเฉลี่ย',
            ]}
            {...TOOLTIP_PROPS}
          />
          <ReferenceLine
            x={peak.hour}
            stroke={CHART_COLORS.accentInk}
            strokeDasharray="4 4"
            label={{ value: `สูงสุด ${peak.hour}`, fill: CHART_COLORS.accentInk, fontSize: 12 }}
          />
          <Area
            type="monotone"
            dataKey="averageKw"
            stroke={CHART_COLORS.line}
            strokeWidth={3}
            fill="url(#solarProfileFill)"
            connectNulls={false}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
      <p className="meta">สรุปค่าเฉลี่ยจากผลรายชั่วโมงของทุกวันในช่วงพยากรณ์ เพื่อให้เห็นรูปทรงการผลิตโดยรวม</p>
    </div>
  )
}
