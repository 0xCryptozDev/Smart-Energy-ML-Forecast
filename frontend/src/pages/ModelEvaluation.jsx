import { useEffect, useState } from 'react'
import { getModelEvaluation } from '../services/api.js'
import { Skeleton } from '../components/Skeleton.jsx'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CHART_COLORS, TOOLTIP_PROPS } from '../components/chartTheme.js'

const MODEL_LABELS = {
  ridge: 'Ridge Regression',
  random_forest: 'Random Forest',
  extra_trees: 'Extra Trees',
  gradient_boosting: 'Gradient Boosting',
  hist_gradient_boosting: 'Histogram Gradient Boosting',
  xgboost: 'XGBoost',
}

function metric(value, digits = 3) {
  return Number.isFinite(value) ? value.toFixed(digits) : '-'
}

function shortName(name) {
  return {
    ridge: 'Ridge',
    random_forest: 'RF',
    extra_trees: 'Extra Trees',
    gradient_boosting: 'GB',
    hist_gradient_boosting: 'HistGB',
    xgboost: 'XGB',
  }[name] ?? name
}

function ForecastBars({ rows, unit }) {
  const data = rows.map(([name, entry]) => ({
    name: shortName(name),
    test: entry.test?.mae_kw ?? entry.test?.mae_kwh,
    unseen: entry.unseen_system?.mae_kw ?? entry.unseen_system?.mae_kwh,
  }))
  return (
    <div className="benchmark-chart">
      <div className="chart-title-row">
        <strong>MAE บน Test เทียบกับระบบที่ไม่เคยฝึก</strong>
        <span>ยิ่งต่ำยิ่งดี · {unit}</span>
      </div>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={data} margin={{ top: 18, right: 12, bottom: 12, left: 0 }}>
          <CartesianGrid stroke="var(--grid)" strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey="name" tick={{ fontSize: 12, fill: CHART_COLORS.tick }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fontSize: 12, fill: CHART_COLORS.tick }} axisLine={false} tickLine={false} width={48} />
          <Tooltip formatter={(value, name) => [`${Number(value).toFixed(4)} ${unit}`, name === 'test' ? 'Test' : 'Unseen system']} {...TOOLTIP_PROPS} />
          <Legend formatter={(value) => value === 'test' ? 'Test set' : 'ระบบที่ไม่เคยฝึก'} />
          <Bar dataKey="test" fill={CHART_COLORS.line} radius={[5, 5, 0, 0]} maxBarSize={30} />
          <Bar dataKey="unseen" fill={CHART_COLORS.bar} radius={[5, 5, 0, 0]} maxBarSize={30} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function InvestmentBars({ rows, selected }) {
  const data = rows.map(([name, targets]) => ({
    name: shortName(name),
    value: targets.payback_years?.mae,
    selected: name === selected,
  }))
  return (
    <div className="benchmark-chart">
      <div className="chart-title-row">
        <strong>ความคลาดเคลื่อนของปีคืนทุน</strong>
        <span>MAE · ยิ่งต่ำยิ่งดี</span>
      </div>
      <ResponsiveContainer width="100%" height={290}>
        <BarChart data={data} margin={{ top: 18, right: 12, bottom: 12, left: 0 }}>
          <CartesianGrid stroke="var(--grid)" strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey="name" tick={{ fontSize: 12, fill: CHART_COLORS.tick }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fontSize: 12, fill: CHART_COLORS.tick }} axisLine={false} tickLine={false} width={44} unit=" ปี" />
          <Tooltip formatter={(value) => [`${Number(value).toFixed(3)} ปี`, 'MAE ปีคืนทุน']} {...TOOLTIP_PROPS} />
          <Bar dataKey="value" radius={[6, 6, 0, 0]} maxBarSize={50}>
            {data.map((point) => <Cell key={point.name} fill={point.selected ? CHART_COLORS.line : CHART_COLORS.bar} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function ClassifierDonut({ metrics }) {
  const score = Number(metrics?.roc_auc) || 0
  const data = [
    { name: 'ROC-AUC', value: score * 100 },
    { name: 'ส่วนที่เหลือ', value: 100 - score * 100 },
  ]
  return (
    <div className="mini-donut">
      <ResponsiveContainer width="100%" height={170}>
        <PieChart>
          <Pie data={data} dataKey="value" innerRadius={49} outerRadius={67} startAngle={90} endAngle={-270} stroke="none">
            <Cell fill={CHART_COLORS.positive} />
            <Cell fill="var(--rule)" />
          </Pie>
        </PieChart>
      </ResponsiveContainer>
      <div className="mini-donut-center"><strong>{metric(score, 3)}</strong><span>ROC-AUC</span></div>
    </div>
  )
}

function ForecastBenchmark({ title, unit, report }) {
  if (!report?.candidates) return null
  const rows = Object.entries(report.candidates)
  return (
    <article className="card evaluation-card">
      <div className="card-header">
        <div>
          <h2>{title}</h2>
          <p className="card-sub">เลือกจาก validation ตามเวลา แล้วรายงานผล test และระบบที่ไม่เคยอยู่ในชุดฝึก</p>
        </div>
        <span className="badge">{unit}</span>
      </div>
      <ForecastBars rows={rows} unit={unit} />
      <div className="table-scroll">
        <table className="metrics-table">
          <thead>
            <tr>
              <th>โมเดล</th>
              <th>Validation MAE</th>
              <th>Test MAE</th>
              <th>Test RMSE</th>
              <th>Test R²</th>
              <th>Unseen MAE</th>
              <th>Unseen R²</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, entry]) => {
              const test = entry.test ?? {}
              const unseen = entry.unseen_system ?? {}
              return (
                <tr key={name} className={name === report.selected_model ? 'selected-model' : undefined}>
                  <td>
                    {MODEL_LABELS[name] ?? name}
                    {name === report.selected_model && <span className="winner-badge">เลือกใช้</span>}
                  </td>
                  <td>{metric(entry.validation_mae, 4)}</td>
                  <td>{metric(test.mae_kw ?? test.mae_kwh, 4)}</td>
                  <td>{metric(test.rmse_kw ?? test.rmse_kwh, 4)}</td>
                  <td>{metric(test.r2, 4)}</td>
                  <td>{metric(unseen.mae_kw ?? unseen.mae_kwh, 4)}</td>
                  <td>{metric(unseen.r2, 4)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="meta">Holdout system ID: {report.holdout_system_id} · จำนวนแถว test {report.test?.rows ?? '-'}</p>
    </article>
  )
}

function InvestmentBenchmark({ report }) {
  if (!report?.test) return null
  const rows = Object.entries(report.test)
  return (
    <article className="card evaluation-card">
      <div className="card-header">
        <div>
          <h2>โมเดลความคุ้มทุนและการลงทุน</h2>
          <p className="card-sub">ทดสอบกับจังหวัดที่กันออกจากชุดฝึกทั้งจังหวัด</p>
        </div>
        <span className="badge">3 targets</span>
      </div>
      <div className="investment-eval-visuals">
        <InvestmentBars rows={rows} selected={report.selected_model} />
        <div className="classifier-card">
          <ClassifierDonut metrics={report.viability_classifier} />
          <div>
            <strong>ตัวจำแนกความคุ้มทุน</strong>
            <p>Accuracy {metric(report.viability_classifier?.accuracy, 4)}</p>
            <p>ROC-AUC {metric(report.viability_classifier?.roc_auc, 4)}</p>
          </div>
        </div>
      </div>
      <div className="table-scroll">
        <table className="metrics-table investment-metrics">
          <thead>
            <tr>
              <th>โมเดล</th>
              <th>ผลิตไฟ MAE (kWh/ปี)</th>
              <th>ประหยัด MAE (บาท/ปี)</th>
              <th>คืนทุน MAE (ปี)</th>
              <th>คืนทุน R²</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, targets]) => (
              <tr key={name} className={name === report.selected_model ? 'selected-model' : undefined}>
                <td>
                  {MODEL_LABELS[name] ?? name}
                  {name === report.selected_model && <span className="winner-badge">เลือกใช้</span>}
                </td>
                <td>{metric(targets.annual_generation_kwh?.mae, 1)}</td>
                <td>{metric(targets.annual_savings_thb?.mae, 1)}</td>
                <td>{metric(targets.payback_years?.mae, 2)}</td>
                <td>{metric(targets.payback_years?.r2, 4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="evaluation-summary-grid">
        <div className="info-kv">
          <strong>ตัวจำแนกความคุ้มทุน</strong>
          <span>Accuracy {metric(report.viability_classifier?.accuracy, 4)} · ROC-AUC {metric(report.viability_classifier?.roc_auc, 4)}</span>
        </div>
        <div className="info-kv">
          <strong>การแบ่งข้อมูล</strong>
          <span>Train {report.rows?.train ?? '-'} · Validation {report.rows?.validation ?? '-'} · Test {report.rows?.test ?? '-'}</span>
        </div>
      </div>
    </article>
  )
}

export default function ModelEvaluation() {
  const [evaluation, setEvaluation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    getModelEvaluation()
      .then((data) => !cancelled && setEvaluation(data))
      .catch((reason) => !cancelled && setError(reason.message))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [])

  const residential = evaluation?.residential_forecast
  const investment = evaluation?.investment

  return (
    <>
      <div className="page-header">
        <div>
          <h1>ประเมินและเปรียบเทียบโมเดล</h1>
          <p className="page-sub">ผล benchmark จริงของ 6 อัลกอริทึม พร้อม test set และระบบ/จังหวัดที่โมเดลไม่เคยเห็น</p>
        </div>
      </div>

      <div className="intro-grid">
        <article className="card">
          <h2>เลือกโมเดลอย่างไร</h2>
          <p>เลือกจาก validation เท่านั้น แล้วเปิด test set หลังล็อกโมเดลแล้ว ลดโอกาสเลือกโมเดลจากคะแนน test โดยบังเอิญ</p>
        </article>
        <article className="card">
          <h2>อ่านคะแนนอย่างไร</h2>
          <p>MAE/RMSE ยิ่งต่ำยิ่งดี ส่วน R² และ ROC-AUC ยิ่งใกล้ 1 ยิ่งดี ควรดู unseen score ร่วมกับ test score เสมอ</p>
        </article>
        <article className="card">
          <h2>ข้อจำกัดสำคัญ</h2>
          <p>ข้อมูลผลิตไฟมาจากระบบจริงในสหรัฐฯ ส่วนความคุ้มทุนใช้สถานการณ์อ้างอิง จึงควรเก็บข้อมูลบ้านไทยเพิ่มก่อนใช้ตัดสินใจลงทุนขั้นสุดท้าย</p>
        </article>
      </div>

      {loading && <div className="card" role="status"><Skeleton h={220} /></div>}
      {error && <p role="alert" className="state-error">โหลดผลประเมินไม่สำเร็จ: {error}</p>}
      {!loading && !error && !residential && !investment && (
        <p className="state-empty">ยังไม่มี evaluation report จาก pipeline ฝึกโมเดล</p>
      )}

      <div className="evaluation-stack">
        <ForecastBenchmark title="พยากรณ์กำลังผลิตรายชั่วโมง" unit="kW" report={residential?.hourly} />
        <ForecastBenchmark title="พยากรณ์พลังงานรายวัน" unit="kWh/วัน" report={residential?.daily} />
        <InvestmentBenchmark report={investment} />
      </div>
    </>
  )
}
