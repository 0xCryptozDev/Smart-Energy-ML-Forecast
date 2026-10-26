import { useEffect, useState } from 'react'
import { getModelMetrics } from '../services/api.js'

/** จัดรูปเลข metric ทศนิยม 3 ตำแหน่ง (แสดง - ถ้าไม่ใช่ตัวเลข) */
function formatMetric(value) {
  return Number.isFinite(value) ? value.toFixed(3) : '-'
}

const EVAL_GROUPS = [
  {
    key: 'hourly',
    title: 'โมเดลกำลังผลิตรายชั่วโมง · kW',
    cardTitle: 'กำลังผลิตรายชั่วโมง',
    cardSub: 'เปรียบเทียบ Random Forest และ XGBoost · kW',
    unit: 'kW',
    match: (metric) => /hourly|รายชั่วโมง/i.test(`${metric.model_name ?? ''}`),
    aside: [
      { label: 'ชุดข้อมูล', value: 'Kaggle · Solar Power Generation Data', note: 'ข้อมูลกำลังผลิตและสภาพแวดล้อมจากโรงไฟฟ้า 2 แห่งในอินเดีย' },
      { label: 'ข้อมูลอากาศ', value: 'Open-Meteo', note: 'พยากรณ์อากาศรายชั่วโมงสำหรับพื้นที่ที่เลือก' },
    ],
  },
  {
    key: 'daily',
    title: 'โมเดลพลังงานรายวัน · kWh',
    cardTitle: 'พลังงานรายวัน',
    cardSub: 'เปรียบเทียบ Random Forest และ XGBoost · kWh',
    unit: 'kWh',
    match: (metric) => /daily|รายวัน/i.test(`${metric.model_name ?? ''}`),
    aside: [
      { label: 'หน่วยพลังงาน', value: 'kWh ต่อวัน', note: 'โมเดลแยกจากโมเดลรายชั่วโมง (Project.md §6.4)' },
    ],
  },
]

/**
 * ประเมินโมเดล (Project.md §10.3 · ดีไซน์ Figma "Solar-Energy-UI")
 * ตาราง MAE/RMSE/R² จาก GET /api/v1/models/metrics — ห้ามใส่ค่าปลอม (§19)
 * กราฟ Actual vs Predicted รอ endpoint ที่ส่งค่าจริง/ค่าทำนายมา
 */
export default function ModelEvaluation() {
  const [metrics, setMetrics] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    getModelMetrics()
      .then((data) => {
        if (cancelled) return
        setMetrics(Array.isArray(data) ? data : (data?.metrics ?? []))
      })
      .catch((err) => {
        if (!cancelled) setError(err.message)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  // จัดกลุ่มตามงาน (รายชั่วโมง/รายวัน) — กลุ่มที่ไม่เข้าพวกแสดงใน "อื่น ๆ"
  const grouped = EVAL_GROUPS.map((group) => ({
    ...group,
    metrics: metrics.filter(group.match),
  }))
  const groupedIds = new Set(grouped.flatMap((group) => group.metrics))
  const otherMetrics = metrics.filter((metric) => !groupedIds.has(metric))

  return (
    <>
      <div className="page-header">
        <div>
          <h1>ประเมินโมเดล</h1>
          <p className="page-sub">
            ดูคะแนนเปรียบเทียบและกราฟค่าจริงเทียบค่าทำนายของแต่ละโมเดล
          </p>
        </div>
      </div>

      <div className="intro-grid">
        <article className="card">
          <h2 style={{ margin: 0, fontSize: '1rem' }}>หลักการประเมิน</h2>
          <p>
            เปรียบเทียบโมเดล Random Forest และ XGBoost โดยแบ่งชุดทดสอบตามลำดับเวลา
            (time-based holdout) และวัดด้วย MAE, RMSE และ R²
          </p>
        </article>
        <article className="card">
          <h2 style={{ margin: 0, fontSize: '1rem' }}>บริบทข้อมูลไทย</h2>
          <p>
            โมเดลฝึกจากข้อมูลโรงไฟฟ้าในอินเดีย สภาพอากาศ ชนิดแผง และอินเวอร์เตอร์
            มีผลต่อค่าพยากรณ์ในแต่ละพื้นที่ ผลจึงเป็นการประมาณเชิงทดลองสำหรับประเทศไทย
          </p>
        </article>
      </div>

      {loading && <p className="state-loading">กำลังโหลดผลประเมินโมเดล…</p>}
      {error && (
        <p role="alert" className="state-error">
          โหลดผลประเมินไม่สำเร็จ: {error}
        </p>
      )}
      {!loading && !error && metrics.length === 0 && (
        <p className="state-empty">
          ยังไม่มีข้อมูล — ตาราง MAE / RMSE / R² จะแสดงเมื่อเชื่อมต่อ API ผลประเมินโมเดลแล้ว
        </p>
      )}

      {grouped
        .filter((group) => group.metrics.length > 0)
        .map((group) => (
          <section key={group.key}>
            <h2 className="eval-section-title">{group.title}</h2>
            <div className="eval-layout">
              <article className="card">
                <div className="card-header">
                  <div>
                    <h2 style={{ margin: 0, fontSize: '1rem' }}>{group.cardTitle}</h2>
                    <p className="card-sub">{group.cardSub}</p>
                  </div>
                  <span className="badge">{group.unit}</span>
                </div>

                <table className="metrics-table">
                  <thead>
                    <tr>
                      <th>โมเดล</th>
                      <th>เวอร์ชัน</th>
                      <th>MAE</th>
                      <th>RMSE</th>
                      <th>R²</th>
                      <th>ช่วงข้อมูลทดสอบ</th>
                    </tr>
                  </thead>
                  <tbody>
                    {group.metrics.map((metric) => (
                      <tr key={`${metric.model_name}-${metric.model_version}`}>
                        <td>{metric.model_name}</td>
                        <td>{metric.model_version}</td>
                        <td>{formatMetric(metric.mae)}</td>
                        <td>{formatMetric(metric.rmse)}</td>
                        <td>{formatMetric(metric.r2)}</td>
                        <td>{metric.test_period ?? '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                <h3 style={{ fontSize: '0.9rem', margin: '14px 0 0' }}>ค่าจริงเทียบค่าทำนาย</h3>
                <div className="chart-placeholder">
                  แสดงกราฟ Actual vs Predicted เมื่อ API มี endpoint ส่งค่าจริง/ค่าทำนายบน test set
                  (ห้ามใช้ข้อมูลจำลอง ตาม Project.md §19)
                </div>
              </article>

              <aside className="card">
                <h2 style={{ margin: '0 0 6px', fontSize: '1rem' }}>ข้อมูลประกอบ</h2>
                {group.aside.map((row) => (
                  <div className="info-kv" key={row.label}>
                    <strong>{row.label}: {row.value}</strong>
                    <span>{row.note}</span>
                  </div>
                ))}
                {group.metrics[0]?.model_version && (
                  <div className="info-kv">
                    <strong>เวอร์ชันที่แสดง: {group.metrics[0].model_version}</strong>
                  </div>
                )}
                {group.metrics[0]?.test_period && (
                  <div className="info-kv">
                    <strong>ช่วงเวลาชุดทดสอบ</strong>
                    <span>{group.metrics[0].test_period}</span>
                  </div>
                )}
                <div className="info-kv">
                  <strong>การใช้งานในประเทศไทย</strong>
                  <span>ผลอาจต่างกันตามสภาพอากาศและระบบติดตั้งจริง</span>
                </div>
              </aside>
            </div>
          </section>
        ))}

      {otherMetrics.length > 0 && (
        <section>
          <h2 className="eval-section-title">ผลประเมินอื่น ๆ</h2>
          <div className="eval-layout">
            <article className="card">
              <table className="metrics-table">
                <thead>
                  <tr>
                    <th>โมเดล</th>
                    <th>เวอร์ชัน</th>
                    <th>MAE</th>
                    <th>RMSE</th>
                    <th>R²</th>
                    <th>ช่วงข้อมูลทดสอบ</th>
                  </tr>
                </thead>
                <tbody>
                  {otherMetrics.map((metric) => (
                    <tr key={`${metric.model_name}-${metric.model_version}`}>
                      <td>{metric.model_name}</td>
                      <td>{metric.model_version}</td>
                      <td>{formatMetric(metric.mae)}</td>
                      <td>{formatMetric(metric.rmse)}</td>
                      <td>{formatMetric(metric.r2)}</td>
                      <td>{metric.test_period ?? '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </article>
          </div>
        </section>
      )}
    </>
  )
}
