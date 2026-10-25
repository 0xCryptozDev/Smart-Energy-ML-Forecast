import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

/**
 * กราฟเส้นกำลังผลิตรายชั่วโมง (kW) จากผลโมเดล ML รายชั่วโมงเท่านั้น
 * props.data: [{ time: ISO string, power_kw: number }]
 */
export default function HourlyChart({ data = [] }) {
  if (!Array.isArray(data) || data.length === 0) {
    return <p className="state-empty">ยังไม่มีข้อมูลกำลังผลิตรายชั่วโมงจาก API</p>
  }

  const points = data.map((row) => ({
    // TODO: จัดรูปเวลาเป็น Asia/Bangkok ให้สวยงามขึ้นเมื่อตกลง format กับ backend
    label: typeof row.time === 'string' ? row.time.slice(11, 16) : '',
    powerKw: row.power_kw,
  }))

  return (
    <div className="chart-container">
      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={points} margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="label" />
          <YAxis label={{ value: 'kW', angle: -90, position: 'insideLeft' }} />
          <Tooltip formatter={(value) => [`${value} kW`, 'กำลังผลิต']} />
          <Line type="monotone" dataKey="powerKw" stroke="#f5a623" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
