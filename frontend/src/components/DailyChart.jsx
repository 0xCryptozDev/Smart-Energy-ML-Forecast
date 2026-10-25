import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

/**
 * กราฟแท่งพลังงานรวมรายวัน (kWh) — ใช้ค่าจากโมเดลพยากรณ์รายวันโดยตรง
 * (Project.md §6.4: ค่า kWh มาจากโมเดลรายวัน ไม่ใช่ผลรวมจากกราฟรายชั่วโมง)
 * props.data: [{ date: 'YYYY-MM-DD', energy_kwh: number }]
 */
export default function DailyChart({ data = [] }) {
  if (!Array.isArray(data) || data.length === 0) {
    return <p className="state-empty">ยังไม่มีข้อมูลพลังงานรายวันจาก API</p>
  }

  const points = data.map((row) => ({
    label: row.date ?? '',
    energyKwh: row.energy_kwh,
  }))

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={points} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="label" />
          <YAxis label={{ value: 'kWh', angle: -90, position: 'insideLeft' }} />
          <Tooltip formatter={(value) => [`${value} kWh`, 'พลังงานรายวัน']} />
          <Bar dataKey="energyKwh" fill="#4a90d9" isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
      <p className="meta">
        หมายเหตุ: ค่าพลังงานรายวันมาจากโมเดลพยากรณ์รายวันโดยตรง อาจไม่รวมกับกราฟรายชั่วโมงพอดี
      </p>
    </div>
  )
}
