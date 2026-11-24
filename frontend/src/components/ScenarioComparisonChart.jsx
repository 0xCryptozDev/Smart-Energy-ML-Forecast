import {
  Bar,
  BarChart,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS, TOOLTIP_PROPS } from './chartTheme.js'

const METRICS = [
  { key: 'annual_generation_kwh', title: 'ผลผลิตต่อปี', unit: 'kWh/ปี', digits: 0 },
  { key: 'annual_savings_thb', title: 'ประหยัดต่อปี', unit: 'บาท/ปี', digits: 0 },
  { key: 'payback_years', title: 'ระยะคืนทุน', unit: 'ปี', digits: 1 },
]

export default function ScenarioComparisonChart({ scenarios = [] }) {
  if (scenarios.length < 2) return null
  return (
    <article className="card scenario-comparison">
      <div className="card-header">
        <div>
          <h2>เปรียบเทียบสิ่งที่ลองประเมิน</h2>
          <p className="card-sub">ทุกแท่งคือผลจากการเรียกโมเดลแต่ละครั้ง ไม่ได้คำนวณเพิ่มด้วยสูตรการเงิน</p>
        </div>
        <span className="badge">{scenarios.length} ทางเลือก</span>
      </div>
      <div className="comparison-chart-grid">
        {METRICS.map((metric) => (
          <div className="comparison-chart" key={metric.key}>
            <strong>{metric.title}</strong>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={scenarios} margin={{ top: 16, right: 6, bottom: 8, left: -10 }}>
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 12, fill: CHART_COLORS.tick }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: CHART_COLORS.tick }}
                  axisLine={false}
                  tickLine={false}
                  width={54}
                />
                <Tooltip
                  formatter={(value) => [
                    `${Number(value).toLocaleString('th-TH', {
                      minimumFractionDigits: metric.digits,
                      maximumFractionDigits: metric.digits,
                    })} ${metric.unit}`,
                    metric.title,
                  ]}
                  {...TOOLTIP_PROPS}
                />
                <Bar dataKey={metric.key} radius={[6, 6, 0, 0]} maxBarSize={46}>
                  {scenarios.map((scenario, index) => (
                    <Cell
                      key={scenario.id}
                      fill={index === scenarios.length - 1 ? CHART_COLORS.line : CHART_COLORS.bar}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        ))}
      </div>
    </article>
  )
}
