import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS, TOOLTIP_PROPS } from './chartTheme.js'

export default function InvestmentVisuals({ result }) {
  if (!result) return null
  const probabilityPct = Math.max(0, Math.min(100, result.worthwhile_probability * 100))
  const probability = [
    { name: 'แนวโน้มคุ้มทุน', value: probabilityPct },
    { name: 'ความไม่แน่นอน', value: 100 - probabilityPct },
  ]
  const payback = [{ label: 'ระยะคืนทุน', years: result.payback_years }]

  return (
    <div className="investment-visual-grid">
      <article className="card compact-chart-card">
        <div className="card-header">
          <div>
            <h2>ความเชื่อมั่นของโมเดล</h2>
            <p className="card-sub">ความน่าจะเป็นที่ถูกจัดว่าอยู่ในเกณฑ์อ้างอิง</p>
          </div>
        </div>
        <div className="donut-wrap">
          <ResponsiveContainer width="100%" height={210}>
            <PieChart>
              <Pie
                data={probability}
                dataKey="value"
                nameKey="name"
                innerRadius={66}
                outerRadius={88}
                startAngle={90}
                endAngle={-270}
                paddingAngle={2}
                stroke="none"
              >
                <Cell fill={result.is_worthwhile ? CHART_COLORS.positive : CHART_COLORS.line} />
                <Cell fill="var(--rule)" />
              </Pie>
              <Tooltip formatter={(value) => [`${Number(value).toFixed(1)}%`]} {...TOOLTIP_PROPS} />
            </PieChart>
          </ResponsiveContainer>
          <div className="donut-center" aria-hidden="true">
            <strong>{probabilityPct.toFixed(1)}%</strong>
            <span>ความเชื่อมั่น</span>
          </div>
        </div>
      </article>

      <article className="card compact-chart-card">
        <div className="card-header">
          <div>
            <h2>ระยะคืนทุนบนสเกล 30 ปี</h2>
            <p className="card-sub">เส้นประคือเกณฑ์อ้างอิง 12 ปีของตัวจำแนก</p>
          </div>
        </div>
        <ResponsiveContainer width="100%" height={210}>
          <BarChart data={payback} layout="vertical" margin={{ top: 28, right: 22, bottom: 20, left: 4 }}>
            <XAxis
              type="number"
              domain={[0, 30]}
              unit=" ปี"
              tick={{ fontSize: 12, fill: CHART_COLORS.tick }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis type="category" dataKey="label" hide />
            <Tooltip formatter={(value) => [`${Number(value).toFixed(1)} ปี`, 'คืนทุน']} {...TOOLTIP_PROPS} />
            <ReferenceLine
              x={12}
              stroke={CHART_COLORS.accentInk}
              strokeDasharray="4 4"
              label={{ value: '12 ปี', fill: CHART_COLORS.accentInk, fontSize: 12, position: 'top' }}
            />
            <Bar dataKey="years" fill={CHART_COLORS.line} radius={[0, 9, 9, 0]} maxBarSize={34} />
          </BarChart>
        </ResponsiveContainer>
      </article>
    </div>
  )
}
