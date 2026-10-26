import { useEffect, useState } from 'react'
import { getModelMetrics } from '../services/api.js'


/** จัดรูปเลข metric ทศนิยม 3 ตำแหน่ง (แสดง - ถ้าไม่ใช่ตัวเลข) */
function formatMetric(value) {
  return Number.isFinite(value) ? value.toFixed(3) : '-'
}

/**
 * Model Evaluation (Project.md §10.3)
 * เรียก GET /api/v1/models/metrics จริงทุกครั้งที่เปิดหน้า — ไม่มีค่า MAE/RMSE/R² ปลอม
 * ตอนนี้ backend ยังเป็น stub ตอบ 501 จึงแสดง error alert แทนตาราง
 * และจะแสดง empty state ก็ต่อเมื่อ API ตอบสำเร็จแต่ list ว่าง
 */
export default function ModelEvaluation() {
  const [metrics, setMetrics] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    getModelMetrics()
      .then((data) => {
        if (cancelled) return
        // TODO: ตกลงรูปแบบ response กับ backend (array ของ {model_name, model_version, mae, rmse, r2, test_period})
        const list = Array.isArray(data) ? data : (data?.metrics ?? [])
        setMetrics(list)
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
    <section aria-labelledby="evaluation-title">
      <h2 id="evaluation-title">Model Evaluation</h2>
      <p className="page-hint">
        เปรียบเทียบผลประเมิน Random Forest และ XGBoost บน test set ที่แยกตามลำดับเวลา
      </p>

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

      {metrics.length > 0 && (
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
            {metrics.map((metric) => (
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
      )}

      {/* TODO: กราฟ Actual vs Predicted บน test set — ต้องรอ endpoint ที่ส่งค่า actual/predicted จริง
          (Recharts ScatterChart/LineChart) ห้ามใช้ข้อมูลจำลอง */}
      <h3>Actual vs Predicted</h3>
      <div className="chart-placeholder" data-testid="actual-vs-predicted-placeholder">
        แสดงกราฟ Actual vs Predicted เมื่อมีข้อมูลจาก API แล้ว
      </div>

      <h3>ข้อจำกัดของโมเดล</h3>
      <p className="meta">
        โมเดลฝึกจากชุดข้อมูลโรงไฟฟ้าโซลาร์ในประเทศอินเดีย จึงยังไม่ได้รับการยืนยันความแม่นยำกับระบบจริงในประเทศไทย
      </p>
    </section>
  )
}
