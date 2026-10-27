import { useEffect, useState } from 'react'
import { getModelMetrics } from '../services/api.js'
import { Skeleton } from '../components/Skeleton.jsx'

/** จัดรูปเลข metric (แสดง - ถ้าไม่ใช่ตัวเลข) */
function formatMetric(value) {
  return Number.isFinite(value) ? value.toFixed(3) : '-'
}

/** ดึงค่า metric รองรับทั้ง key ตรง ๆ และ key ท้ายหน่วย (mae_kw / mae_kwh) */
function pickMetric(obj, base) {
  if (!obj || typeof obj !== 'object') return null
  for (const key of [base, `${base}_kw`, `${base}_kwh`]) {
    if (Number.isFinite(obj[key])) return obj[key]
  }
  return null
}

function metricsOf(obj) {
  return {
    mae: pickMetric(obj, 'mae'),
    rmse: pickMetric(obj, 'rmse'),
    r2: pickMetric(obj, 'r2'),
    nmae: pickMetric(obj, 'nmae'),
  }
}

const MODEL_LABELS = {
  baseline_climatology: 'Baseline (climatology)',
  random_forest: 'Random Forest',
  xgboost: 'XGBoost',
}

/** ชื่อเงื่อนไขจาก key ใน results เช่น test / test_night / test_plant_4135001.0 */
function conditionLabel(key) {
  if (key === 'test') return 'รวม test set'
  if (key.includes('night')) return 'กลางคืน (test_night)'
  if (key.includes('plant')) {
    return `ต่อโรง (plant ${key.replace('test_plant_', '').replace(/\.0$/, '')})`
  }
  return key
}

/**
 * จัดรูปข้อมูลจาก GET /api/v1/models/metrics — รองรับ 2 รูปแบบ:
 * 1) report object ตาม evaluation_report.json (มี results: baseline/RF/XGB
 *    + แยก test_night / test_plant_*) ที่ฝั่ง C อ่านจาก artifact มาส่ง
 * 2) flat rows [{model_name, model_version, mae, rmse, r2, nmae, test_period}]
 * TODO: ยืนยัน response schema ฉบับจบกับ backend แล้วปรับให้เหลือรูปแบบเดียว
 */
function normalizeEvaluation(data) {
  if (!data || typeof data !== 'object') return null

  if (Array.isArray(data)) {
    return {
      taskTitle: 'ผลประเมินโมเดล',
      unit: '',
      meta: null,
      rows: data
        .filter((row) => row && typeof row === 'object')
        .map((row) => ({
          name: row.model_name ?? 'โมเดล',
          version: row.model_version ?? null,
          testPeriod: row.test_period ?? null,
          test: metricsOf(row),
          conditions: [],
        })),
    }
  }

  if (data.results && typeof data.results === 'object') {
    const unit = data.task === 'daily_energy_kwh' ? 'kWh' : 'kW'
    const rows = Object.entries(data.results).map(([name, entry]) => ({
      name: MODEL_LABELS[name] ?? name,
      version: data.model_version ?? null,
      testPeriod: data.split ?? null,
      test: metricsOf(entry?.test),
      conditions: Object.entries(entry ?? {})
        .filter(([key, value]) => key !== 'test' && value && typeof value === 'object')
        .map(([key, value]) => ({ label: conditionLabel(key), metrics: metricsOf(value) })),
    }))
    return {
      taskTitle:
        data.task === 'daily_energy_kwh'
          ? 'โมเดลพลังงานรายวัน · kWh'
          : 'โมเดลกำลังผลิตรายชั่วโมง · kW',
      unit,
      meta: { selected: data.selected_model, version: data.model_version, split: data.split },
      rows,
    }
  }

  // { models: [...] } — รูปแบบจริงจาก GET /api/v1/models/metrics (docs/api.md):
  // flat rows {model_name, model_version, mae, rmse, r2, test_period} จากการ seed
  // evaluation reports ของทีม A+B ตอน startup
  if (Array.isArray(data.models)) return normalizeEvaluation(data.models)

  // { metrics: [...] } ตามสัญญาเบื้องต้นเดิม
  if (Array.isArray(data.metrics)) return normalizeEvaluation(data.metrics)
  return null
}

function MetricsTable({ rows }) {
  const hasNmae = rows.some((row) => row.test.nmae !== null)
  return (
    <table className="metrics-table">
      <thead>
        <tr>
          <th scope="col">โมเดล</th>
          <th scope="col">MAE</th>
          <th scope="col">RMSE</th>
          <th scope="col">R²</th>
          {hasNmae && <th scope="col">nMAE</th>}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.name}>
            <td>{row.name}</td>
            <td>{formatMetric(row.test.mae)}</td>
            <td>{formatMetric(row.test.rmse)}</td>
            <td>{formatMetric(row.test.r2)}</td>
            {hasNmae && <td>{formatMetric(row.test.nmae)}</td>}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/**
 * ประเมินโมเดล (Project.md §10.3 · ดีไซน์ Figma "Solar-Energy-UI")
 * ตารางเทียบ RF/XGB + baseline จาก API จริง — ห้ามใส่ค่าปลอม (Project.md §19)
 * กราฟ Actual vs Predicted รอ endpoint ที่ส่งค่าจริง/ค่าทำนายมา
 */
export default function ModelEvaluation() {
  const [evaluation, setEvaluation] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    getModelMetrics()
      .then((data) => {
        if (!cancelled) setEvaluation(normalizeEvaluation(data))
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
            เปรียบเทียบโมเดล Random Forest และ XGBoost กับ baseline (climatology)
            โดยแบ่งชุดทดสอบตามลำดับเวลา (time-based split) และวัดด้วย MAE, RMSE, R² และ nMAE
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

      {loading && (
        <div className="card" role="status" style={{ maxWidth: 760 }}>
          <span className="sr-only">กำลังโหลดผลประเมินโมเดล…</span>
          <Skeleton w={220} h={16} style={{ marginBottom: 14 }} />
          {[0, 1, 2, 3].map((row) => (
            <div className="skel-row" key={row}>
              <Skeleton w="30%" />
              <Skeleton w="14%" />
              <Skeleton w="14%" />
              <Skeleton w="10%" />
            </div>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="state-error">
          โหลดผลประเมินไม่สำเร็จ: {error}
        </p>
      )}
      {!loading && !error && (!evaluation || evaluation.rows.length === 0) && (
        <p className="state-empty">
          ยังไม่มีข้อมูลผลประเมินโมเดล — ตาราง MAE / RMSE / R² / nMAE จะแสดงเมื่อระบบมีข้อมูลจาก evaluation reports แล้ว
        </p>
      )}

      {evaluation && evaluation.rows.length > 0 && (
        <section>
          <h2 className="eval-section-title">{evaluation.taskTitle}</h2>

          <div className="eval-layout">
            <article className="card">
              <div className="card-header">
                <div>
                  <h2 style={{ margin: 0, fontSize: '1rem' }}>
                    เปรียบเทียบโมเดลบน test set รวม
                  </h2>
                  {evaluation.meta && (
                    <p className="card-sub">
                      โมเดลที่เลือกใช้: {MODEL_LABELS[evaluation.meta.selected] ?? evaluation.meta.selected}
                      {' · '}
                      เวอร์ชัน {evaluation.meta.version} · {evaluation.meta.split}
                    </p>
                  )}
                </div>
                {evaluation.unit && <span className="badge">{evaluation.unit}</span>}
              </div>

              <MetricsTable rows={evaluation.rows} />

              {evaluation.rows.some((row) => row.conditions.length > 0) && (
                <>
                  <h3 style={{ fontSize: '0.9rem', margin: '14px 0 0' }}>
                    แยกตามเงื่อนไข (กลางคืน / ต่อโรง)
                  </h3>
                  <table className="metrics-table">
                    <thead>
                      <tr>
                        <th scope="col">โมเดล</th>
                        <th scope="col">เงื่อนไข</th>
                        <th scope="col">MAE</th>
                        <th scope="col">RMSE</th>
                        <th scope="col">R²</th>
                        <th scope="col">nMAE</th>
                      </tr>
                    </thead>
                    <tbody>
                      {evaluation.rows.flatMap((row) =>
                        row.conditions.map((condition) => (
                          <tr key={`${row.name}-${condition.label}`}>
                            <td>{row.name}</td>
                            <td>{condition.label}</td>
                            <td>{formatMetric(condition.metrics.mae)}</td>
                            <td>{formatMetric(condition.metrics.rmse)}</td>
                            <td>{formatMetric(condition.metrics.r2)}</td>
                            <td>{formatMetric(condition.metrics.nmae)}</td>
                          </tr>
                        )),
                      )}
                    </tbody>
                  </table>
                </>
              )}

              <h3 style={{ fontSize: '0.9rem', margin: '14px 0 0' }}>ค่าจริงเทียบค่าทำนาย</h3>
              <div className="chart-placeholder">
                แสดงกราฟ Actual vs Predicted เมื่อ API มี endpoint ส่งค่าจริง/ค่าทำนายบน test set
                (ห้ามใช้ข้อมูลจำลอง ตาม Project.md §19)
              </div>
            </article>

            <aside className="card">
              <h2 style={{ margin: '0 0 6px', fontSize: '1rem' }}>ข้อมูลประกอบ</h2>
              <div className="info-kv">
                <strong>ชุดข้อมูล: Kaggle · Solar Power Generation Data</strong>
                <span>ข้อมูลกำลังผลิตและสภาพแวดล้อมจากโรงไฟฟ้า 2 แห่งในอินเดีย</span>
              </div>
              <div className="info-kv">
                <strong>ข้อมูลอากาศ: Open-Meteo</strong>
                <span>พยากรณ์อากาศรายชั่วโมงสำหรับพื้นที่ที่เลือก</span>
              </div>
              {evaluation.rows[0]?.testPeriod && (
                <div className="info-kv">
                  <strong>การแบ่งชุดข้อมูล</strong>
                  <span>{evaluation.rows[0].testPeriod}</span>
                </div>
              )}
              <div className="info-kv">
                <strong>การใช้งานในประเทศไทย</strong>
                <span>ผลอาจต่างกันตามสภาพอากาศ ขนาดระบบ แผง และอินเวอร์เตอร์จริง</span>
              </div>
            </aside>
          </div>
        </section>
      )}
    </>
  )
}
