import { useEffect, useState } from 'react'
import { getForecast, getForecastHistory } from '../services/api.js'
import HourlyChart from '../components/HourlyChart.jsx'
import DailyChart from '../components/DailyChart.jsx'
import RecommendationCard from '../components/RecommendationCard.jsx'
import DisclaimerNote from '../components/DisclaimerNote.jsx'

const PAGE_SIZE = 10

/** จัดรูปเวลา ISO -> วันที่+เวลาแบบอ่านง่าย (Asia/Bangkok) */
function formatDateTime(iso) {
  if (typeof iso !== 'string') return '-'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return date.toLocaleString('th-TH', {
    dateStyle: 'short',
    timeStyle: 'short',
    timeZone: 'Asia/Bangkok',
  })
}

/** จัดรูปเลขทศนิยม 1 ตำแหน่ง (แสดง - ถ้าไม่ใช่ตัวเลข) */
function formatNumber(value) {
  return Number.isFinite(value) ? value.toFixed(1) : '-'
}

/**
 * Forecast History (Project.md 10.2)
 * เรียก API จริงเท่านั้น — ห้ามข้อมูลปลอม (Project.md 19)
 * ตอนนี้ backend ยังตอบ 501 จึงแสดง error alert; เมื่อ backend พร้อม
 * ตารางจะโชว์และกดปุ่มในแถวเพื่อเปิดรายละเอียดผลเดิม (GET /forecasts/{id})
 */
export default function History() {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(null)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // สถานะของแผงรายละเอียดผลเดิม
  const [detail, setDetail] = useState(null)
  const [detailId, setDetailId] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    // TODO: ยืนยันพารามิเตอร์ pagination (page/limit) กับ backend (ตอนนี้ยังเป็น stub)
    getForecastHistory({ page, limit: PAGE_SIZE })
      .then((data) => {
        if (cancelled) return
        // รองรับทั้ง array ตรง ๆ และ {items, total} ตามสัญญาเบื้องต้น
        const list = Array.isArray(data) ? data : (data?.items ?? [])
        setItems(list)
        setTotal(Array.isArray(data) ? null : (data?.total ?? null))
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
  }, [page])

  function openDetail(forecastId) {
    setDetailId(forecastId)
    setDetail(null)
    setDetailError(null)
    setDetailLoading(true)
    getForecast(forecastId)
      .then((data) => setDetail(data))
      .catch((err) => setDetailError(err.message))
      .finally(() => setDetailLoading(false))
  }

  const totalPages = total !== null ? Math.max(1, Math.ceil(total / PAGE_SIZE)) : null
  const canPrev = page > 1
  const canNext = totalPages !== null ? page < totalPages : items.length === PAGE_SIZE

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
        <>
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
                <tr
                  key={item.forecast_id}
                  className={detailId === item.forecast_id ? 'row-selected' : ''}
                >
                  <td>{formatDateTime(item.forecast_created_at ?? item.created_at)}</td>
                  <td>{item.province ?? '-'}</td>
                  <td>{formatNumber(item.system_capacity_kwp)}</td>
                  <td>{item.model_version ?? '-'}</td>
                  <td>
                    <button
                      type="button"
                      className="link-button"
                      onClick={() => openDetail(item.forecast_id)}
                    >
                      ดูผลพยากรณ์เดิม
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="pagination">
            <button type="button" disabled={!canPrev} onClick={() => setPage((p) => p - 1)}>
              ก่อนหน้า
            </button>
            <span className="pagination-info">
              หน้า {page}
              {totalPages !== null ? ` / ${totalPages}` : ''}
            </span>
            <button type="button" disabled={!canNext} onClick={() => setPage((p) => p + 1)}>
              ถัดไป
            </button>
          </div>

          {detailLoading && <p className="state-loading">กำลังโหลดรายละเอียด…</p>}
          {detailError && (
            <p role="alert" className="state-error">
              โหลดรายละเอียดไม่สำเร็จ: {detailError}
            </p>
          )}
          {detail && (
            <div className="detail-panel">
              <h3>
                ผลพยากรณ์เดิม · {detail.province} · {formatNumber(detail.system_capacity_kwp)} kWp
              </h3>
              <p className="meta">
                รุ่นโมเดล: {detail.model_version ?? '-'} · timezone: {detail.timezone ?? 'Asia/Bangkok'}
              </p>
              <HourlyChart data={detail.hourly ?? []} />
              <DailyChart data={detail.daily ?? []} />
              <RecommendationCard recommendations={detail.recommended_hours ?? []} />
              <DisclaimerNote text={detail.disclaimer} />
            </div>
          )}
        </>
      )}
    </section>
  )
}
