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
    // แปลงเวลาเป็น Asia/Bangkok เสมอ (Project.md §5.3) รองรับทั้ง ISO UTC และ +07:00
    label:
      typeof row.time === 'string'
        ? new Date(row.time).toLocaleTimeString('th-TH', {
            hour: '2-digit',
            minute: '2-digit',
            timeZone: 'Asia/Bangkok',
          })
        : '',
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
