import { useEffect, useState } from 'react'
import { getForecastHistory } from '../services/api.js'

/**
 * Forecast History (Project.md §10.2)
 * เรียก getForecastHistory() จริงทุกครั้งที่เปิดหน้า — ไม่มีข้อมูลปลอม
 * ตอนนี้ backend ยังเป็น stub ตอบ 501 จึงแสดง error alert แทนตาราง
 * และจะแสดง empty state “ยังไม่มีข้อมูล” ก็ต่อเมื่อ API ตอบสำเร็จแต่ list ว่าง
 */
export default function History() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    getForecastHistory()
      .then((data) => {
        if (cancelled) return
        // TODO: ตกลงรูปแบบ response กับ backend (array ตรง ๆ หรือ {items, total})
        const list = Array.isArray(data) ? data : (data?.items ?? [])
        setItems(list)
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
    <section aria-labelledby="history-title">
      <h2 id="history-title">Forecast History</h2>
      <p className="page-hint">ประวัติการพยากรณ์ย้อนหลัง แยกตามวันที่ จังหวัด และขนาดระบบ</p>

      {loading && <p className="state-loading">กำลังโหลดประวัติ…</p>}
      {error && (
        <p role="alert" className="state-error">
          โหลดประวัติไม่สำเร็จ: {error}
        </p>
      )}
      {!loading && !error && items.length === 0 && (
        <p className="state-empty">ยังไม่มีข้อมูล — จะแสดงผลเมื่อเชื่อมต่อ API ประวัติการพยากรณ์แล้ว</p>
      )}

      {items.length > 0 && (
        <table className="history-table">
          <thead>
            <tr>
              <th>วันที่พยากรณ์</th>
              <th>จังหวัด</th>
              <th>ขนาดระบบ (kWp)</th>
              <th>โมเดล</th>
              <th>รายละเอียด</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.forecast_id}>
                {/* TODO: คอลัมน์เหล่านี้ต้องตรงกับ response ของ GET /api/v1/forecasts จริง */}
                <td>{item.forecast_created_at ?? item.created_at ?? '-'}</td>
                <td>{item.province ?? '-'}</td>
                <td>{item.system_capacity_kwp ?? '-'}</td>
                <td>{item.model_version ?? '-'}</td>
                <td>{item.forecast_id ?? '-'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
