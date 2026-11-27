import { useEffect, useMemo, useState } from 'react'
import { getForecast, getForecastHistory } from '../services/api.js'
import HourlyChart from '../components/HourlyChart.jsx'
import DailyChart from '../components/DailyChart.jsx'
import DisclaimerNote from '../components/DisclaimerNote.jsx'
import { Skeleton } from '../components/Skeleton.jsx'
import { ChevronDownIcon } from '../components/Icons.jsx'
import { friendlyModelName } from '../utils/modelLabels.js'

const PAGE_SIZE = 10

/** เวลา ISO -> วันที่+เวลาแบบอ่านง่าย (Asia/Bangkok) */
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

function formatNumber(value) {
  return Number.isFinite(value)
    ? value.toLocaleString('th-TH', {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
      })
    : '-'
}

function formatMoney(value) {
  return Number.isFinite(value)
    ? `${value.toLocaleString('th-TH', { maximumFractionDigits: 0 })} บาท`
    : '-'
}

function peakKwOf(hourly) {
  const peak = (hourly ?? []).reduce(
    (best, row) => (best === null || row.power_kw > best.power_kw ? row : best),
    null
  )
  return peak ? peak.power_kw : null
}

/**
 * ประวัติการพยากรณ์ (Project.md §10.2 · ดีไซน์ Figma "Solar-Energy-UI")
 * ตารางด้านซ้าย + แผงรายละเอียดด้านขวา — เรียก API จริงเท่านั้น (ห้ามข้อมูลปลอม §19)
 */
export default function History() {
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(null)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  // ฟิลเตอร์ฝั่งหน้าเว็บ (จากรายการที่โหลดมาแล้ว) — รอ backend รองรับ filter จริง
  const [search, setSearch] = useState('')
  const [provinceFilter, setProvinceFilter] = useState('')

  const [selectedId, setSelectedId] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    // pagination ตามสเปก docs/api.md — page (≥1) + page_size (1–100)
    getForecastHistory({ page, page_size: PAGE_SIZE })
      .then((data) => {
        if (cancelled) return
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

  function selectItem(forecastId) {
    if (selectedId === forecastId) return
    setSelectedId(forecastId)
    setDetail(null)
    setDetailError(null)
    setDetailLoading(true)
    getForecast(forecastId)
      .then((data) => setDetail(data))
      .catch((err) => setDetailError(err.message))
      .finally(() => setDetailLoading(false))
  }

  useEffect(() => {
    if (
      !loading &&
      items.length > 0 &&
      !items.some((item) => item.forecast_id === selectedId)
    ) {
      selectItem(items[0].forecast_id)
    }
  }, [loading, items, selectedId])

  const provinces = useMemo(() => {
    const names = new Set(
      items
        .map((item) => item.province)
        .filter((name) => typeof name === 'string')
    )
    return [...names]
  }, [items])

  const filtered = useMemo(() => {
    const keyword = search.trim().toLowerCase()
    return items.filter((item) => {
      if (provinceFilter && item.province !== provinceFilter) return false
      if (!keyword) return true
      const haystack = [
        item.forecast_id,
        item.province,
        item.created_at ?? item.forecast_created_at,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      return haystack.includes(keyword)
    })
  }, [items, search, provinceFilter])

  const selected = items.find((item) => item.forecast_id === selectedId)
  const totalPages =
    total !== null ? Math.max(1, Math.ceil(total / PAGE_SIZE)) : null
  const canPrev = page > 1
  const canNext =
    totalPages !== null ? page < totalPages : items.length === PAGE_SIZE

  return (
    <>
      <div className="page-header">
        <div>
          <h1>ประวัติพยากรณ์และความคุ้มทุน</h1>
          <p className="page-sub">เปิดดูผลผลิตไฟฟ้าและผลประเมินการลงทุนที่ทำต่อจากรอบเดียวกัน</p>
        </div>
        <span className="page-header-meta">
          {total !== null ? `${total} รายการ` : `${PAGE_SIZE} รายการต่อหน้า`}
        </span>
      </div>

      <div className="history-filters">
        <label className="field" style={{ maxWidth: 380 }}>
          ค้นหา
          <span className="field-control">
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="ค้นหาวันที่หรือจังหวัด"
              aria-label="ค้นหาประวัติการพยากรณ์"
            />
          </span>
        </label>
        <label className="field" style={{ maxWidth: 240 }}>
          จังหวัด
          <span className="field-control">
            <select
              value={provinceFilter}
              onChange={(event) => setProvinceFilter(event.target.value)}
              aria-label="กรองตามจังหวัด"
            >
              <option value="">ทุกจังหวัด</option>
              {provinces.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
            <span className="field-suffix" aria-hidden="true">
              <ChevronDownIcon size={14} />
            </span>
          </span>
        </label>
      </div>

      {loading && (
        <div
          className="card"
          role="status"
          style={{ padding: '4px var(--card-pad)' }}
        >
          <span className="sr-only">กำลังโหลดประวัติ…</span>
          <div className="skel-row" style={{ borderTop: 'none' }}>
            <Skeleton w="24%" h={12} />
            <Skeleton w="16%" h={12} />
            <Skeleton w="12%" h={12} />
            <Skeleton w="18%" h={12} />
          </div>
          {[0, 1, 2, 3, 4, 5].map((row) => (
            <div className="skel-row" key={row}>
              <Skeleton w="22%" />
              <Skeleton w="18%" />
              <Skeleton w="10%" />
              <Skeleton w="16%" />
            </div>
          ))}
        </div>
      )}
      {error && (
        <p role="alert" className="state-error">
          โหลดประวัติไม่สำเร็จ: {error}
        </p>
      )}
      {!loading && !error && items.length === 0 && (
        <p className="state-empty">
          ยังไม่มีข้อมูล — จะแสดงผลเมื่อเชื่อมต่อ API ประวัติการพยากรณ์แล้ว
        </p>
      )}

      {items.length > 0 && (
        <div className="history-layout">
          <div className="card" style={{ padding: 0, overflow: 'hidden' }}>
            <table className="history-table">
              <caption className="sr-only">
                ประวัติการพยากรณ์ทั้งหมด เลือกแถวเพื่อเปิดรายละเอียด
              </caption>
              <thead>
                <tr>
                  <th scope="col">วันที่พยากรณ์</th>
                  <th scope="col">จังหวัด</th>
                  <th scope="col">กำลังติดตั้ง (kWp)</th>
                  <th scope="col">ความคุ้มทุน</th>
                  <th scope="col">โมเดล</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((item) => (
                  <tr
                    key={item.forecast_id}
                    tabIndex={0}
                    aria-current={
                      selectedId === item.forecast_id ? 'true' : undefined
                    }
                    className={
                      selectedId === item.forecast_id ? 'row-selected' : ''
                    }
                    onClick={() => selectItem(item.forecast_id)}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault()
                        selectItem(item.forecast_id)
                      }
                    }}
                  >
                    <td>
                      {formatDateTime(
                        item.forecast_created_at ?? item.created_at
                      )}
                    </td>
                    <td>{item.province ?? '-'}</td>
                    <td>{formatNumber(item.system_capacity_kwp)}</td>
                    <td>
                      <span className={`history-investment-status${item.has_investment ? ' is-complete' : ''}`}>
                        {item.has_investment
                          ? `ประเมินแล้ว ${item.investment_count ?? 1} ครั้ง`
                          : 'ยังไม่ประเมิน'}
                      </span>
                    </td>
                    <td>
                      <span
                        className="model-label"
                        title={item.model_version ?? undefined}
                      >
                        {friendlyModelName(item.model_version)}
                      </span>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={5} className="empty-cell">
                      ไม่พบรายการที่ตรงกับเงื่อนไข
                    </td>
                  </tr>
                )}
              </tbody>
            </table>

            <div className="pagination" style={{ padding: '0 12px 12px' }}>
              <button
                type="button"
                className="button-secondary"
                disabled={!canPrev}
                onClick={() => setPage((p) => p - 1)}
              >
                ก่อนหน้า
              </button>
              <span className="pagination-info">
                หน้า {page}
                {totalPages !== null ? ` / ${totalPages}` : ''}
              </span>
              <button
                type="button"
                className="button-secondary"
                disabled={!canNext}
                onClick={() => setPage((p) => p + 1)}
              >
                ถัดไป
              </button>
            </div>
          </div>

          <aside className="card">
            {!selectedId && (
              <p className="state-empty" style={{ margin: 0 }}>
                เลือกรายการจากตารางเพื่อดูรายละเอียดรอบพยากรณ์
              </p>
            )}

            {selectedId && (
              <>
                <h2 className="detail-title">รายละเอียดรอบพยากรณ์</h2>
                <p className="detail-sub">
                  {selected?.forecast_id
                    ? `รอบ #${selected.forecast_id} · ${formatDateTime(
                        selected.forecast_created_at ?? selected.created_at
                      )}`
                    : selectedId}
                </p>

                {detailLoading && (
                  <p className="state-loading" role="status">
                    กำลังโหลดรายละเอียด…
                  </p>
                )}
                {detailError && (
                  <p role="alert" className="state-error">
                    โหลดรายละเอียดไม่สำเร็จ: {detailError}
                  </p>
                )}

                {detail && (
                  <div className="fade-swap" key={String(selectedId)}>
                    <div className="kv-row">
                      <span>จังหวัด</span>
                      <strong>{detail.province ?? '-'}</strong>
                    </div>
                    <div className="kv-row">
                      <span>กำลังติดตั้ง</span>
                      <strong>
                        {formatNumber(detail.system_capacity_kwp)} kWp
                      </strong>
                    </div>
                    <div className="kv-row">
                      <span>กำลังสูงสุดรายชั่วโมง</span>
                      <strong>
                        {peakKwOf(detail.hourly) !== null
                          ? `${formatNumber(peakKwOf(detail.hourly))} kW`
                          : '-'}
                      </strong>
                    </div>
                    <div className="kv-row">
                      <span>พลังงานรายวัน (วันแรก)</span>
                      <strong>
                        {detail.daily?.[0]
                          ? `${formatNumber(Number(detail.daily[0].energy_kwh))} kWh`
                          : '-'}
                      </strong>
                    </div>
                    <div className="kv-row">
                      <span>โมเดล</span>
                      <strong title={detail.model_version ?? undefined}>
                        {friendlyModelName(detail.model_version)}
                      </strong>
                    </div>

                    <section className="history-investment-block">
                      <div className="history-investment-head">
                        <div>
                          <span className="eyebrow">ประวัติที่เชื่อมกับรอบนี้</span>
                          <h3>ผลประเมินความคุ้มทุน</h3>
                        </div>
                        <span className="badge">{detail.investments?.length ?? 0} ครั้ง</span>
                      </div>
                      {detail.investments?.length > 0 ? (
                        <div className="history-investment-list">
                          {detail.investments.map((estimate, index) => (
                            <article key={estimate.investment_id} className="history-investment-card">
                              <div className="history-investment-card-head">
                                <strong>การประเมิน #{detail.investments.length - index}</strong>
                                <time>{formatDateTime(estimate.created_at)}</time>
                              </div>
                              <div className="history-investment-values">
                                <span><small>ราคาติดตั้ง</small><strong>{formatMoney(estimate.installation_cost_thb)}</strong></span>
                                <span><small>ค่าไฟ/เดือน</small><strong>{formatMoney(estimate.monthly_electricity_bill_thb)}</strong></span>
                                <span><small>ประหยัด/ปี</small><strong>{formatMoney(estimate.annual_savings_thb)}</strong></span>
                                <span><small>คืนทุน</small><strong>{formatNumber(estimate.payback_years)} ปี</strong></span>
                              </div>
                            </article>
                          ))}
                        </div>
                      ) : (
                        <p className="state-empty history-investment-empty">
                          รอบนี้ยังไม่ได้ประเมินความคุ้มทุนต่อ
                        </p>
                      )}
                    </section>

                    <div className="detail-note">
                      <DisclaimerNote text={detail.disclaimer} />
                    </div>

                    <h3 style={{ fontSize: '0.95rem', marginBottom: 4 }}>
                      กำลังผลิตรายชั่วโมง
                    </h3>
                    <HourlyChart data={detail.hourly ?? []} />
                    <h3 style={{ fontSize: '0.95rem', marginBottom: 4 }}>
                      พลังงานรายวัน
                    </h3>
                    <DailyChart data={detail.daily ?? []} />
                  </div>
                )}
              </>
            )}
          </aside>
        </div>
      )}
    </>
  )
}
